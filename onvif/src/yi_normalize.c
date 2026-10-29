// SPDX-License-Identifier: MIT
// Single-threaded H264 RTSP demux and header normalization; no video decoding.
#include <libavformat/avformat.h>
#include <libavcodec/bsf.h>
#include <libavutil/error.h>
#include <stdio.h>
#include <signal.h>
#include <unistd.h>
static volatile sig_atomic_t stopped;
static void stop(int n) { (void)n;stopped=1; }
static int interrupt(void*p) { (void)p;return stopped; }
static void fail(int e,const char*where) { char s[128];av_strerror(e,s,sizeof(s));fprintf(stderr,"%s: %s\n",where,s); }
int main(int argc,char**argv) {
 if(argc!=3) { fprintf(stderr,"usage: %s RTSP_URL OUTPUT_FIFO\n",argv[0]);return 2; }
 signal(SIGINT,stop);signal(SIGTERM,stop);signal(SIGPIPE,SIG_IGN);
 av_log_set_level(AV_LOG_ERROR);
 AVFormatContext* in=avformat_alloc_context();
 in->probesize=262144;in->max_analyze_duration=5000000;
 in->interrupt_callback.callback=interrupt;
 AVDictionary*opts=NULL;
 av_dict_set(&opts,"rtsp_transport","tcp",0);
 av_dict_set(&opts,"allowed_media_types","video",0);
 av_dict_set(&opts,"timeout","10000000",0);
 int e=avformat_open_input(&in,argv[1],NULL,&opts);av_dict_free(&opts);
 if(e<0){fail(e,"open RTSP");return 1;}
 e=avformat_find_stream_info(in,NULL);
 if(e<0){fail(e,"probe RTSP");return 1;}
 int video=-1;
 for(unsigned i=0;i<in->nb_streams;i++)if(in->streams[i]->codecpar->codec_id==AV_CODEC_ID_H264){video=i;break;}
 if(video<0){fprintf(stderr,"H264 stream missing\n");return 1;}
 fprintf(stderr,"H264 parameters: extradata=%d bytes, %dx%d\n",in->streams[video]->codecpar->extradata_size,in->streams[video]->codecpar->width,in->streams[video]->codecpar->height);
 AVBSFContext*bsf=NULL;
 e=av_bsf_list_parse_str("h264_metadata=aud=insert,dump_extra",&bsf);
 if(e<0){fail(e,"create filter");return 1;}
 avcodec_parameters_copy(bsf->par_in,in->streams[video]->codecpar);
 bsf->time_base_in=in->streams[video]->time_base;
 if((e=av_bsf_init(bsf))<0){fail(e,"init filter");return 1;}
 FILE*out=fopen(argv[2],"wb");if(!out){perror("FIFO");return 1;}
 setvbuf(out,NULL,_IONBF,0);
 if(bsf->par_out->extradata_size>0)fwrite(bsf->par_out->extradata,1,bsf->par_out->extradata_size,out);
 AVPacket*p=av_packet_alloc();AVPacket*q=av_packet_alloc();unsigned long count=0;
 while(!stopped&&(e=av_read_frame(in,p))>=0){
  if(p->stream_index!=video){av_packet_unref(p);continue;}
  e=av_bsf_send_packet(bsf,p);av_packet_unref(p);
  if(e<0){fail(e,"filter send");break;}
  while((e=av_bsf_receive_packet(bsf,q))>=0){
   if(fwrite(q->data,1,q->size,out)!=(size_t)q->size){stopped=1;perror("write FIFO");}
   count++;av_packet_unref(q);if(stopped)break;
  }
  if(e!=AVERROR(EAGAIN)&&e!=AVERROR_EOF&&e<0){fail(e,"filter receive");break;}
 }
 fprintf(stderr,"normalizer stopped after %lu packets\n",count);
 av_packet_free(&p);av_packet_free(&q);fclose(out);av_bsf_free(&bsf);avformat_close_input(&in);
 return stopped?0:1;
}
