// SPDX-License-Identifier: MIT
// Live access units with source timestamps: no file clock or per-viewer input FIFO.
#include "liveMedia.hh"
#include "BasicUsageEnvironment.hh"
#include "yi_au.h"
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/stat.h>
#include <netinet/tcp.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include <errno.h>
#include <time.h>

struct Nal { unsigned offset,size; };
struct Unit {
 unsigned refs,count,size;uint64_t id,pts;bool key;
 Nal nals[64];uint8_t data[1];
};
static void release(Unit* u){if(u && --u->refs==0)free(u);}
static volatile char stopped;
static void stop(int){stopped=1;}
class Source;
class Store {
public:
 UsageEnvironment& env;int fd;Source* sources=nullptr;
 uint8_t sps[1024]{},pps[1024]{};unsigned spsSize=0,ppsSize=0;
 Unit* ring[64]{};unsigned first=0,count=0,bytes=0;
 uint64_t nextId=1,received=0,rejected=0,lastWire=0;
 bool needKey=true;TaskToken healthTask=nullptr;
 Store(UsageEnvironment& e,int socket):env(e),fd(socket) {
  env.taskScheduler().setBackgroundHandling(fd,SOCKET_READABLE,readable,this);
  healthTask=env.taskScheduler().scheduleDelayedTask(10000000,health,this);
 }
 ~Store(){
  env.taskScheduler().unscheduleDelayedTask(healthTask);
  env.taskScheduler().turnOffBackgroundReadHandling(fd);clear();
 }
 void clear(){while(count)discard();}
 void discard(){Unit* u=ring[first];bytes-=u->size;release(u);first=(first+1)%64;count--;}
 void publish(const uint8_t* data,size_t size);
 static void readable(void* data,int);
 static void health(void* data);
};
class Source: public H264VideoStreamFramer {
public:
 Source* next;Store& store;Unit* unit=nullptr;unsigned nal=0;
 uint64_t cursor;bool needKey=true;TaskToken delivery=nullptr;
 static Source* createNew(Store& store){return new Source(store);}
 void wake(){
  if(isCurrentlyAwaitingData() && !delivery)
   delivery=envir().taskScheduler().scheduleDelayedTask(0,deliver,this);
 }
protected:
 Source(Store& s):H264VideoStreamFramer(s.env,nullptr,False,False,False),
  next(s.sources),store(s),cursor(s.nextId) {
  s.sources=this;
  // Wait for the next live IDR rather than replaying a cached GOP into Protect.
  saveCopyOfSPS(s.sps,s.spsSize);saveCopyOfPPS(s.pps,s.ppsSize);
 }
 ~Source() override {
  envir().taskScheduler().unscheduleDelayedTask(delivery);release(unit);
  Source** p=&store.sources;while(*p && *p!=this)p=&(*p)->next;
  if(*p)*p=next;
 }
 void doGetNextFrame() override {wake();}
 void doStopGettingFrames() override {
  envir().taskScheduler().unscheduleDelayedTask(delivery);
  release(unit);unit=nullptr;needKey=true;cursor=store.nextId;
 }
 static void deliver(void* data) {
  Source* s=(Source*)data;s->delivery=nullptr;
  if(!s->isCurrentlyAwaitingData())return;
  if(s->unit && s->nal==s->unit->count){release(s->unit);s->unit=nullptr;}
  if(!s->unit) {
   if(s->store.count && s->cursor<s->store.ring[s->store.first]->id)s->needKey=true;
   for(unsigned i=0;i<s->store.count;i++) {
    Unit* u=s->store.ring[(s->store.first+i)%64];
    if(u->id<s->cursor)continue;
    s->cursor=u->id+1;
    if(s->needKey && !u->key)continue;
    s->unit=u;u->refs++;s->nal=0;s->needKey=false;break;
   }
  }
  if(!s->unit)return;
  Nal n=s->unit->nals[s->nal++];
  if(n.size>s->fMaxSize){s->handleClosure();return;}
  memcpy(s->fTo,s->unit->data+n.offset,n.size);
  unsigned type=s->fTo[0]&31;
  if(type==7)s->saveCopyOfSPS(s->fTo,n.size);
  if(type==8)s->saveCopyOfPPS(s->fTo,n.size);
  s->fFrameSize=n.size;s->fNumTruncatedBytes=0;
  s->fPresentationTime.tv_sec=s->unit->pts/1000000;
  s->fPresentationTime.tv_usec=s->unit->pts%1000000;
  s->fDurationInMicroseconds=0;s->fPictureEndMarker=s->nal==s->unit->count;
  FramedSource::afterGetting(s);
 }
};
static unsigned startCode(const uint8_t* p,unsigned size,unsigned i) {
 if(i+3<size && p[i]==0 && p[i+1]==0 && p[i+2]==0 && p[i+3]==1)return 4;
 if(i+2<size && p[i]==0 && p[i+1]==0 && p[i+2]==1)return 3;
 return 0;
}
void Store::publish(const uint8_t* record,size_t length) {
 if(!yi_valid(record,length)){rejected++;needKey=true;return;}
 unsigned size=yi_get32(record+4),flags=yi_get32(record+8);
 uint64_t wire=yi_get64(record+24);
 if(!(flags&YI_AU_RESET) && lastWire && wire!=lastWire+1)needKey=true;
 lastWire=wire;
 Unit* u=(Unit*)calloc(1,sizeof(Unit)+size);
 if(!u){rejected++;needKey=true;return;}
 u->refs=1;u->size=size;u->pts=yi_get64(record+16);memcpy(u->data,record+YI_AU_HEADER,size);
 bool vcl=false;unsigned aud=0;
 for(unsigned i=0;i<size;) {
  unsigned prefix=startCode(u->data,size,i);
  if(!prefix){i++;continue;}
  unsigned begin=i+prefix,end=begin;
  while(end<size && !startCode(u->data,size,end))end++;
  if(end>begin) {
   if(u->count==64){release(u);rejected++;needKey=true;return;}
   u->nals[u->count++]={begin,end-begin};
   unsigned type=u->data[begin]&31;
   vcl|=type>=1 && type<=5;u->key|=type==5;aud+=type==9;
  }
  i=end;
 }
 if(!u->count || !vcl || aud>1 || !u->pts || ((flags&YI_AU_KEY)!=0)!=u->key) {
  release(u);rejected++;needKey=true;return;
 }
 if((needKey || (flags&YI_AU_RESET)) && !u->key){release(u);rejected++;return;}
 for(unsigned i=0;i<u->count;i++) {
  Nal n=u->nals[i];unsigned type=u->data[n.offset]&31;
  if(type==7 && n.size<=sizeof(sps)){spsSize=n.size;memcpy(sps,u->data+n.offset,n.size);}
  if(type==8 && n.size<=sizeof(pps)){ppsSize=n.size;memcpy(pps,u->data+n.offset,n.size);}
 }
 if(flags&YI_AU_RESET)clear();
 needKey=false;u->id=nextId++;
 while(count && (count==64 || bytes+size>256*1024))discard();
 ring[(first+count)%64]=u;count++;bytes+=size;received++;
 for(Source* s=sources;s;s=s->next)s->wake();
}
void Store::readable(void* data,int) {
 Store* s=(Store*)data;static uint8_t record[YI_AU_MAX+YI_AU_HEADER];
 for(unsigned i=0;i<32;i++) {
  ssize_t n=recv(s->fd,record,sizeof(record),MSG_DONTWAIT|MSG_TRUNC);
  if(n<0){if(errno!=EAGAIN && errno!=EWOULDBLOCK && errno!=EINTR)s->rejected++;break;}
  if((size_t)n>sizeof(record)){s->rejected++;s->needKey=true;continue;}
  s->publish(record,(size_t)n);
 }
}
void Store::health(void* data) {
 Store* s=(Store*)data;unsigned clients=0;for(Source* p=s->sources;p;p=p->next)clients++;
 FILE* f=fopen("/tmp/yi-native-rtsp-health.json.new","w");
 if(f){fprintf(f,"{\"updated_unix\":%lld,\"received_au\":%llu,\"rejected_au\":%llu,\"queued_au\":%u,\"queued_bytes\":%u,\"sources\":%u}\n",
  (long long)time(nullptr),(unsigned long long)s->received,(unsigned long long)s->rejected,s->count,s->bytes,clients);
  fclose(f);rename("/tmp/yi-native-rtsp-health.json.new","/tmp/yi-native-rtsp-health.json");}
 s->healthTask=s->env.taskScheduler().scheduleDelayedTask(10000000,health,s);
}
class Subsession: public OnDemandServerMediaSubsession {
 Store& store;
public:
 static Subsession* createNew(Store& s){return new Subsession(s);}
protected:
 Subsession(Store& s):OnDemandServerMediaSubsession(s.env,True),store(s){}
 FramedSource* createNewStreamSource(unsigned,unsigned& bitrate) override {
  bitrate=1000;if(!store.spsSize || !store.ppsSize)return nullptr;
  return Source::createNew(store);
 }
 RTPSink* createNewRTPSink(Groupsock* gs,unsigned char payload,FramedSource*) override {
  return H264VideoRTPSink::createNew(envir(),gs,payload,store.sps,store.spsSize,store.pps,store.ppsSize);
 }
};
class IPv4Server: public RTSPServer {
public:
 static RTSPServer* create(UsageEnvironment& env,Port port) {
  int fd=setUpOurSocket(env,port,AF_INET);return fd<0?nullptr:new IPv4Server(env,fd,port);
 }
protected:
 GenericMediaServer::ClientConnection* createNewClientConnection(int fd,struct sockaddr_storage const& addr) override {
  int enabled=1;setsockopt(fd,IPPROTO_TCP,TCP_NODELAY,&enabled,sizeof(enabled));
  return RTSPServer::createNewClientConnection(fd,addr);
 }
private:
 IPv4Server(UsageEnvironment& e,int fd,Port p):RTSPServer(e,fd,-1,p,nullptr,0){}
};
int main(int argc,char** argv) {
 if(argc!=3){fprintf(stderr,"usage: %s UNIX_SOCKET PORT\n",argv[0]);return 2;}
 char* end=nullptr;unsigned long port=strtoul(argv[2],&end,10);
 struct sockaddr_un addr{};addr.sun_family=AF_UNIX;
 if(!end || *end || port<1024 || port>65535 || strlen(argv[1])>=sizeof(addr.sun_path))return 2;
 strcpy(addr.sun_path,argv[1]);
 struct stat status;
 if(lstat(argv[1],&status)==0) {
  if(!S_ISSOCK(status.st_mode)){fprintf(stderr,"Refusing to replace non-socket path\n");return 1;}
  int probe=socket(AF_UNIX,SOCK_DGRAM,0);
  int active=connect(probe,(struct sockaddr*)&addr,sizeof(addr));int error=errno;close(probe);
  if(active==0 || error!=ECONNREFUSED){fprintf(stderr,"Local socket already active or inaccessible\n");return 1;}
  if(unlink(argv[1])<0){perror("remove stale socket");return 1;}
 } else if(errno!=ENOENT){perror("local socket path");return 1;}
 int fd=socket(AF_UNIX,SOCK_DGRAM|SOCK_NONBLOCK,0);
 if(fd<0 || bind(fd,(struct sockaddr*)&addr,sizeof(addr))<0){perror("bind local socket");return 1;}
 chmod(argv[1],0600);
 int size=256*1024;setsockopt(fd,SOL_SOCKET,SO_RCVBUF,&size,sizeof(size));
 signal(SIGPIPE,SIG_IGN);signal(SIGINT,stop);signal(SIGTERM,stop);
 TaskScheduler* scheduler=BasicTaskScheduler::createNew();
 UsageEnvironment* env=BasicUsageEnvironment::createNew(*scheduler);
 OutPacketBuffer::maxSize=YI_AU_MAX;
 Store store(*env,fd);
 RTSPServer* server=IPv4Server::create(*env,port);
 if(!server){fprintf(stderr,"RTSP: %s\n",env->getResultMsg());close(fd);unlink(argv[1]);return 1;}
 ServerMediaSession* media=ServerMediaSession::createNew(*env,"ch0_0.h264","Yi","Yi live H264");
 media->addSubsession(Subsession::createNew(store));server->addServerMediaSession(media);
 fprintf(stderr,"RTSP ready on port %lu; atomic access units and source timestamps\n",port);
 env->taskScheduler().doEventLoop(&stopped);
 Medium::close(server);close(fd);unlink(argv[1]);return 0;
}
