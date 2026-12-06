// SPDX-License-Identifier: MIT
// Camera RTSP -> complete, timestamped H264 access units. No decoding/encoding.
#define _GNU_SOURCE
#include <libavformat/avformat.h>
#include <libavcodec/bsf.h>
#include <libavutil/error.h>
#include <libavutil/time.h>
#include "libavformat/rtsp.h"
#include "libavformat/url.h"
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/uio.h>
#include <stdio.h>
#include <signal.h>
#include <unistd.h>
#include <string.h>
#include <errno.h>
#include "yi_au.h"

static volatile sig_atomic_t stopped;
static int damaged;
static int64_t deadline;
static uint64_t read_count,sent_count,drop_count,sessions,source_errors,socket_errors,last_pts;
static void stop(int n) { (void)n;stopped=1; }
static void avlog(void* context,int level,const char* format,va_list args) {
 (void)context;(void)args;
 // TCP from the old camera server can silently lose interleaved bytes under
 // pressure. Reject the first affected AU, not just the later read timeout.
 if(level<=AV_LOG_ERROR || strstr(format,"bad cseq") || strstr(format,"RTP: missed")
    || strstr(format,"missing picture") || strstr(format,"Invalid NAL"))damaged=1;
}
static int interrupt(void* p) { (void)p;return stopped || av_gettime_relative()>deadline; }
static void fail(int e,const char* where) {
 char s[128];av_strerror(e,s,sizeof(s));fprintf(stderr,"%s: %s\n",where,s);
}
static void health(void) {
 static int64_t last;
 int64_t now=av_gettime_relative();
 if(now-last<10000000)return;
 last=now;
 FILE* f=fopen("/tmp/yi-native-normalize-health.json.new","w");
 if(!f)return;
 fprintf(f,"{\"updated_unix\":%lld,\"read_au\":%llu,\"sent_au\":%llu,\"dropped_au\":%llu,\"sessions\":%llu,\"source_errors\":%llu,\"socket_errors\":%llu,\"last_pts_us\":%llu}\n",
  (long long)(av_gettime()/1000000),(unsigned long long)read_count,
  (unsigned long long)sent_count,(unsigned long long)drop_count,
  (unsigned long long)sessions,(unsigned long long)source_errors,
  (unsigned long long)socket_errors,(unsigned long long)last_pts);
 fclose(f);rename("/tmp/yi-native-normalize-health.json.new","/tmp/yi-native-normalize-health.json");
}
static int session(const char* url,int out,struct sockaddr_un* dest) {
 AVFormatContext* in=avformat_alloc_context();
 AVBSFContext* bsf=NULL;AVPacket* p=NULL;AVPacket* q=NULL;AVDictionary* opts=NULL;
 int e=AVERROR(ENOMEM),video=-1,waiting_key=1,reset=1;
 int64_t origin=AV_NOPTS_VALUE,wall_origin=0;
 uint64_t sequence=0;
 if(!in)goto done;
 damaged=0;
 in->interrupt_callback.callback=interrupt;
 av_dict_set(&opts,"rtsp_transport","tcp",0);
 av_dict_set(&opts,"allowed_media_types","video",0);
 av_dict_set(&opts,"timeout","3000000",0);
 deadline=av_gettime_relative()+8000000;
 e=avformat_open_input(&in,url,NULL,&opts);av_dict_free(&opts);
 if(e<0)goto done;
 RTSPState* rt=in->priv_data;
 int tcp=ffurl_get_file_handle(rt->rtsp_hd),receive_size=256*1024;
 if(setsockopt(tcp,SOL_SOCKET,SO_RCVBUFFORCE,&receive_size,sizeof(receive_size))<0)
  setsockopt(tcp,SOL_SOCKET,SO_RCVBUF,&receive_size,sizeof(receive_size));
 // SDP supplies SPS/PPS. Do not accumulate old video before draining RTSP/TCP.
 for(unsigned i=0;i<in->nb_streams;i++)
  if(in->streams[i]->codecpar->codec_id==AV_CODEC_ID_H264){video=(int)i;break;}
 if(video<0){e=AVERROR_STREAM_NOT_FOUND;goto done;}
 e=av_bsf_list_parse_str("h264_metadata=aud=insert,dump_extra",&bsf);
 if(e<0)goto done;
 e=avcodec_parameters_copy(bsf->par_in,in->streams[video]->codecpar);
 if(e<0)goto done;
 bsf->time_base_in=in->streams[video]->time_base;
 if((e=av_bsf_init(bsf))<0)goto done;
 p=av_packet_alloc();q=av_packet_alloc();
 if(!p||!q){e=AVERROR(ENOMEM);goto done;}
 sessions++;
 while(!stopped) {
  deadline=av_gettime_relative()+3000000;
  e=av_read_frame(in,p);
  if(e<0)break;
  if(damaged){e=AVERROR_INVALIDDATA;drop_count++;break;}
  if(p->stream_index!=video){av_packet_unref(p);continue;}
  read_count++;
  if(p->flags&AV_PKT_FLAG_CORRUPT){
   drop_count++;e=AVERROR_INVALIDDATA;break;
  }
  e=av_bsf_send_packet(bsf,p);av_packet_unref(p);
  if(e<0)goto done;
  while((e=av_bsf_receive_packet(bsf,q))>=0) {
   if(damaged){e=AVERROR_INVALIDDATA;drop_count++;goto done;}
   sequence++;
   if((waiting_key && !(q->flags&AV_PKT_FLAG_KEY)) || q->size<=0 || q->size>YI_AU_MAX) {
    drop_count++;waiting_key=1;av_packet_unref(q);continue;
   }
   int64_t pts=q->pts!=AV_NOPTS_VALUE?q->pts:q->dts;
   int64_t now=av_gettime(),mapped=now;
   if(pts!=AV_NOPTS_VALUE) {
    int64_t media=av_rescale_q(pts,bsf->time_base_out,AV_TIME_BASE_Q);
    if(origin==AV_NOPTS_VALUE){origin=media;wall_origin=now;}
    mapped=wall_origin+(media-origin);
    if(mapped<now-2000000 || mapped>now+2000000){origin=media;wall_origin=now;mapped=now;}
    // The source's nominal RTP clock can run ahead of real capture cadence.
    // Keep source intervals, but never add artificial future playback delay.
    if(mapped>now){wall_origin-=mapped-now;mapped=now;}
   }
   if(mapped<=(int64_t)last_pts)mapped=(int64_t)last_pts+1000;
   uint8_t header[YI_AU_HEADER];
   unsigned flags=(q->flags&AV_PKT_FLAG_KEY?YI_AU_KEY:0)|(reset?YI_AU_RESET:0);
   yi_header(header,(uint32_t)q->size,flags,(uint64_t)mapped,sequence);
   struct iovec pieces[2]={{header,sizeof(header)},{q->data,(size_t)q->size}};
   struct msghdr message={0};
   message.msg_name=dest;message.msg_namelen=sizeof(*dest);
   message.msg_iov=pieces;message.msg_iovlen=2;
   // A local datagram is all-or-nothing. Never wait for a viewer or publish
   // part of an access unit. After a drop, resume only at a keyframe.
   ssize_t n=sendmsg(out,&message,MSG_DONTWAIT|MSG_NOSIGNAL);
   if(n!=(ssize_t)(sizeof(header)+q->size)) {
    socket_errors++;drop_count++;waiting_key=1;
   } else {sent_count++;last_pts=(uint64_t)mapped;waiting_key=0;reset=0;}
   av_packet_unref(q);health();
  }
  if(e!=AVERROR(EAGAIN)&&e!=AVERROR_EOF) {
   goto done;
  }
  health();
 }
done:
 av_dict_free(&opts);av_packet_free(&p);av_packet_free(&q);av_bsf_free(&bsf);
 deadline=av_gettime_relative()+1000000;avformat_close_input(&in);
 return e;
}
int main(int argc,char** argv) {
 if(argc!=3){fprintf(stderr,"usage: %s RTSP_URL UNIX_SOCKET\n",argv[0]);return 2;}
 signal(SIGINT,stop);signal(SIGTERM,stop);signal(SIGPIPE,SIG_IGN);
 av_log_set_level(AV_LOG_WARNING);av_log_set_callback(avlog);
 struct sockaddr_un dest={0};dest.sun_family=AF_UNIX;
 if(strlen(argv[2])>=sizeof(dest.sun_path)){fprintf(stderr,"Socket path too long\n");return 2;}
 strcpy(dest.sun_path,argv[2]);
 int out=socket(AF_UNIX,SOCK_DGRAM|SOCK_NONBLOCK,0);
 if(out<0){perror("local socket");return 1;}
 int size=YI_AU_MAX;setsockopt(out,SOL_SOCKET,SO_SNDBUF,&size,sizeof(size));
 fprintf(stderr,"Timestamped H264 access units; atomic local transport; source RTSP/TCP\n");
 int64_t last_log=0;
 while(!stopped) {
  int e=session(argv[1],out,&dest);
  if(stopped)break;
  source_errors++;health();
  if(av_gettime_relative()-last_log>60000000){fail(e,"reconnecting source");last_log=av_gettime_relative();}
  for(int i=0;i<10&&!stopped;i++)av_usleep(100000);
 }
 close(out);return 0;
}
