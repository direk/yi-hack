#define _GNU_SOURCE
#include <sys/socket.h>
#include <sys/select.h>
#include <arpa/inet.h>
#include <netinet/tcp.h>
#include <pthread.h>
#include <signal.h>
#include <unistd.h>
#include <errno.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>

#ifndef MSG_NOSIGNAL
#define MSG_NOSIGNAL 0
#endif

typedef struct {
    unsigned char header[16384];
    size_t used, skip, body;
    unsigned long dropped;
    int response;
    char camera_ip[INET_ADDRSTRLEN];
} filter;

static int send_all(int fd,const void *data,size_t length) {
    const unsigned char *p=data;
    while(length){
        ssize_t n=send(fd,p,length,MSG_NOSIGNAL);
        if(n<0 && errno==EINTR)continue;
        if(n<=0)return -1;
        p+=n;length-=(size_t)n;
    }
    return 0;
}

static int forward_header(filter *f,int fd) {
    if(!f->response)return send_all(fd,f->header,f->used);
    /* The old server omits its listening port in Content-Base/RTP-Info.
     * Keep clients on this proxy; SDP track control URLs are relative. */
    char *p=(char*)f->header,*uri;
    while((uri=strstr(p,"rtsp://"))){
        char *slash=strchr(uri+7,'/');
        if(!slash)break;
        if(send_all(fd,p,(size_t)(uri-p)))return -1;
        char authority[96];
        int n=snprintf(authority,sizeof(authority),"rtsp://%s:28554",f->camera_ip);
        if(n<=0||(size_t)n>=sizeof(authority)||send_all(fd,authority,(size_t)n))return -1;
        p=slash;
    }
    return send_all(fd,p,strlen(p));
}

/* Preserve complete RTSP requests/bodies; discard client-to-camera interleaved
 * RTP/RTCP. The original 2015 server mistakes '$' RTCP for RTSP commands.
 * Video and server-to-client audio packets pass through without modification. */
static int feed(filter *f,int upstream,const unsigned char *data,size_t length) {
    while(length){
        if(f->skip){size_t n=length<f->skip?length:f->skip;f->skip-=n;data+=n;length-=n;continue;}
        if(f->body){size_t n=length<f->body?length:f->body;if(send_all(upstream,data,n))return -1;f->body-=n;data+=n;length-=n;continue;}
        if(f->used>=sizeof(f->header)-1)return -1;
        f->header[f->used++]=*data++;length--;
        if(f->header[0]=='$'){
            if(f->used==4){
                size_t length=((size_t)f->header[2]<<8)|f->header[3];
                if(f->response){if(send_all(upstream,f->header,4))return -1;f->body=length;}
                else {f->skip=length;f->dropped++;}
                f->used=0;
            }
            continue;
        }
        if(f->used>=4&&!memcmp(f->header+f->used-4,"\r\n\r\n",4)){
            f->header[f->used]=0;
            char *p=(char*)f->header;
            while((p=strstr(p,"\r\n"))){
                p+=2;
                if(!strncasecmp(p,"Content-Length:",15)){
                    char *end=NULL;errno=0;
                    unsigned long n=strtoul(p+15,&end,10);
                    if(errno||end==p+15||n>1048576)return -1;
                    f->body=n;
                }
            }
            if(forward_header(f,upstream))return -1;
            f->used=0;
        }
    }
    return 0;
}

#ifndef FILTER_TEST
static pthread_mutex_t lock=PTHREAD_MUTEX_INITIALIZER;
static int clients=0;
static struct sockaddr_in upstream_address;

static void *relay(void *arg) {
    int client=*(int*)arg;free(arg);
    int upstream=socket(AF_INET,SOCK_STREAM,0);
    struct sockaddr_in addr=upstream_address;
    filter f={0},out={0};unsigned char buffer[16384];
    out.response=1;
    struct sockaddr_in local={0};socklen_t local_size=sizeof(local);
    if(getsockname(client,(struct sockaddr*)&local,&local_size)||
       !inet_ntop(AF_INET,&local.sin_addr,out.camera_ip,sizeof(out.camera_ip)))goto done;
    if(upstream<0||connect(upstream,(struct sockaddr*)&addr,sizeof(addr)))goto done;
    int one=1;
    setsockopt(upstream,IPPROTO_TCP,TCP_NODELAY,&one,sizeof(one));
    setsockopt(client,IPPROTO_TCP,TCP_NODELAY,&one,sizeof(one));
    struct timeval timeout={5,0};
    setsockopt(upstream,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof(timeout));
    setsockopt(client,SOL_SOCKET,SO_SNDTIMEO,&timeout,sizeof(timeout));
    fprintf(stderr,"RTSP session opened\n");
    while(1){
        fd_set rfds;FD_ZERO(&rfds);FD_SET(client,&rfds);FD_SET(upstream,&rfds);
        struct timeval idle={90,0};
        int n=select((client>upstream?client:upstream)+1,&rfds,NULL,NULL,&idle);
        if(n<0&&errno==EINTR)continue;
        if(n<=0)break;
        if(FD_ISSET(client,&rfds)){
            ssize_t count=recv(client,buffer,sizeof(buffer),0);
            if(count<=0||feed(&f,upstream,buffer,(size_t)count))break;
        }
        if(FD_ISSET(upstream,&rfds)){
            ssize_t count=recv(upstream,buffer,sizeof(buffer),0);
            if(count<=0||feed(&out,client,buffer,(size_t)count))break;
        }
    }
done:
    fprintf(stderr,"RTSP session closed; filtered frames=%lu\n",f.dropped);
    close(client);if(upstream>=0)close(upstream);
    pthread_mutex_lock(&lock);clients--;pthread_mutex_unlock(&lock);
    return NULL;
}

int main(int argc,char **argv) {
    memset(&upstream_address,0,sizeof(upstream_address));
    upstream_address.sin_family=AF_INET;
    upstream_address.sin_port=htons(554);
    upstream_address.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
    if(argc==3){
        char *end;long port=strtol(argv[2],&end,10);
        if(*end||port<1||port>65535||inet_pton(AF_INET,argv[1],&upstream_address.sin_addr)!=1){fprintf(stderr,"Invalid upstream address/port\n");return 1;}
        upstream_address.sin_port=htons((unsigned short)port);
    } else if(argc!=1){fprintf(stderr,"Usage: rtsp_filter [upstream_IP upstream_port]\n");return 1;}
    signal(SIGPIPE,SIG_IGN);
    int listener=socket(AF_INET,SOCK_STREAM,0),one=1;
    if(listener<0){perror("socket");return 1;}
    setsockopt(listener,SOL_SOCKET,SO_REUSEADDR,&one,sizeof(one));
    struct sockaddr_in addr={0};addr.sin_family=AF_INET;addr.sin_port=htons(28554);addr.sin_addr.s_addr=htonl(INADDR_ANY);
    fprintf(stderr,"pid=%d fd=%d desired=%d\n",getpid(),listener,ntohs(addr.sin_port));
    int br=bind(listener,(struct sockaddr*)&addr,sizeof(addr));int be=errno;
    fprintf(stderr,"bind result=%d errno=%d\n",br,be);
    int lr=br? -1:listen(listener,3);
    fprintf(stderr,"listen result=%d errno=%d\n",lr,errno);
    if(br||lr){perror("listen");return 1;}
    fprintf(stderr,"RTSP filter listening on 28554, upstream port %d\n",ntohs(upstream_address.sin_port));
    while(1){
        int client=accept(listener,NULL,NULL);
        if(client<0){if(errno==EINTR)continue;break;}
        pthread_mutex_lock(&lock);
        if(clients>=3){pthread_mutex_unlock(&lock);close(client);continue;}
        clients++;pthread_mutex_unlock(&lock);
        int *arg=malloc(sizeof(int));
        if(!arg){close(client);pthread_mutex_lock(&lock);clients--;pthread_mutex_unlock(&lock);continue;}
        *arg=client;
        pthread_attr_t attr;pthread_attr_init(&attr);pthread_attr_setstacksize(&attr,128*1024);
        pthread_attr_setdetachstate(&attr,PTHREAD_CREATE_DETACHED);
        pthread_t t;
        int err=pthread_create(&t,&attr,relay,arg);pthread_attr_destroy(&attr);
        if(err){free(arg);close(client);pthread_mutex_lock(&lock);clients--;pthread_mutex_unlock(&lock);}
    }
    close(listener);return 1;
}
#else
#include <assert.h>
int main(void) {
    /* Regression: arbitrary TCP boundaries, pipelining, binary '$' inside
     * request bodies, and zero-length interleaved RTCP must be handled. */
    const unsigned char input[]="OPTIONS rtsp://camera/ RTSP/1.0\r\nCSeq: 1\r\n\r\n"
        "$\x01\x00\x04\x80\xc9\x00\x01"
        "SET_PARAMETER rtsp://camera/ RTSP/1.0\r\nContent-Length: 4\r\n\r\n$abc"
        "$\x01\x00\x00"
        "PLAY rtsp://camera/ RTSP/1.0\r\nCSeq: 3\r\n\r\n";
    const char expected[]="OPTIONS rtsp://camera/ RTSP/1.0\r\nCSeq: 1\r\n\r\n"
        "SET_PARAMETER rtsp://camera/ RTSP/1.0\r\nContent-Length: 4\r\n\r\n$abc"
        "PLAY rtsp://camera/ RTSP/1.0\r\nCSeq: 3\r\n\r\n";
    for(size_t stride=1;stride<=sizeof(input);stride++){
        int sv[2];assert(socketpair(AF_UNIX,SOCK_STREAM,0,sv)==0);filter f={0};
        for(size_t i=0;i<sizeof(input)-1;){size_t n=sizeof(input)-1-i;if(n>stride)n=stride;assert(feed(&f,sv[0],input+i,n)==0);i+=n;}
        shutdown(sv[0],SHUT_WR);unsigned char actual[1024];size_t used=0;ssize_t n;
        while((n=read(sv[1],actual+used,sizeof(actual)-used))>0)used+=n;
        assert(used==sizeof(expected)-1);assert(!memcmp(actual,expected,used));assert(f.dropped==2);
        close(sv[0]);close(sv[1]);
    }
    const unsigned char response[]="RTSP/1.0 200 OK\r\nContent-Base: rtsp://127.0.0.1/cam/\r\nContent-Length: 5\r\n\r\nm=abc$\x00\x00\x04\x80\xc9\x00\x01";
    const unsigned char response_expected[]="RTSP/1.0 200 OK\r\nContent-Base: rtsp://192.0.2.40:28554/cam/\r\nContent-Length: 5\r\n\r\nm=abc$\x00\x00\x04\x80\xc9\x00\x01";
    for(size_t stride=1;stride<=sizeof(response);stride++){
        int sv[2];assert(socketpair(AF_UNIX,SOCK_STREAM,0,sv)==0);filter f={0};f.response=1;strcpy(f.camera_ip,"192.0.2.40");
        for(size_t i=0;i<sizeof(response)-1;){size_t n=sizeof(response)-1-i;if(n>stride)n=stride;assert(feed(&f,sv[0],response+i,n)==0);i+=n;}
        shutdown(sv[0],SHUT_WR);unsigned char actual[1024];size_t used=0;ssize_t n;
        while((n=read(sv[1],actual+used,sizeof(actual)-used))>0)used+=n;
        assert(used==sizeof(response_expected)-1);assert(!memcmp(actual,response_expected,used));assert(f.dropped==0);
        close(sv[0]);close(sv[1]);
    }
    puts("PASS: framing, RTCP filtering, response URLs and binary RTP at every chunk boundary.");return 0;
}
#endif
