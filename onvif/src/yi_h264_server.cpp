// SPDX-License-Identifier: MIT
// H.264-only live555 RTSP server. FIFO is held open across client reconnects.
#include "liveMedia.hh"
#include "BasicUsageEnvironment.hh"
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <signal.h>
class Subsession: public H264VideoFileServerMediaSubsession {
public:
  static Subsession* createNew(UsageEnvironment& env, char const* path) { return new Subsession(env,path); }
protected:
  Subsession(UsageEnvironment& env,char const* path): H264VideoFileServerMediaSubsession(env,path,True) {}
  FramedSource* createNewStreamSource(unsigned id,unsigned& bitrate) override {
    bitrate=1000;
    return H264VideoFileServerMediaSubsession::createNewStreamSource(id,bitrate);
  }
};
// IPv4 is required by this camera/NVR deployment; never silently fall back to IPv6.
class IPv4Server: public RTSPServer {
public:
 static RTSPServer* create(UsageEnvironment& env, Port port) {
  int fd=setUpOurSocket(env,port,AF_INET);
  if(fd<0)return nullptr;
  return new IPv4Server(env,fd,port);
 }
private:
 IPv4Server(UsageEnvironment& env,int fd,Port port):RTSPServer(env,fd,-1,port,nullptr,0){}
};
int main(int argc,char**argv) {
  if(argc!=3) { fprintf(stderr,"usage: %s FIFO PORT\n",argv[0]); return 2; }
  signal(SIGPIPE,SIG_IGN);
  int hold=open(argv[1],O_RDWR|O_NONBLOCK);
  if(hold<0) { perror("open FIFO");return 1; }
  unsigned long port=strtoul(argv[2],nullptr,10);
  if(port<1024||port>65535)return 2;
  TaskScheduler* scheduler=BasicTaskScheduler::createNew();
  UsageEnvironment* env=BasicUsageEnvironment::createNew(*scheduler);
  OutPacketBuffer::maxSize=300000;
  RTSPServer* server=IPv4Server::create(*env,port);
  if(!server) { fprintf(stderr,"RTSP: %s\n",env->getResultMsg());return 1; }
  ServerMediaSession* session=ServerMediaSession::createNew(*env,"ch0_0.h264","Yi","Yi H264 normalized stream");
  session->addSubsession(Subsession::createNew(*env,argv[1]));
  server->addServerMediaSession(session);
  fprintf(stderr,"RTSP ready on port %lu\n",port);
  env->taskScheduler().doEventLoop();
  close(hold);
}
