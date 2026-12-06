// SPDX-License-Identifier: MIT
// Atomic local access units. Integers are big endian, never unaligned.
#ifndef YI_AU_H
#define YI_AU_H
#include <stdint.h>
#include <stddef.h>
#define YI_AU_HEADER 32
#define YI_AU_MAX (128 * 1024)
#define YI_AU_KEY 1
#define YI_AU_RESET 2
static inline void yi_put32(uint8_t* p,uint32_t v) {
 p[0]=(uint8_t)(v>>24);p[1]=(uint8_t)(v>>16);p[2]=(uint8_t)(v>>8);p[3]=(uint8_t)v;
}
static inline uint32_t yi_get32(const uint8_t* p) {
 return ((uint32_t)p[0]<<24)|((uint32_t)p[1]<<16)|((uint32_t)p[2]<<8)|p[3];
}
static inline void yi_put64(uint8_t* p,uint64_t v) {yi_put32(p,(uint32_t)(v>>32));yi_put32(p+4,(uint32_t)v);}
static inline uint64_t yi_get64(const uint8_t* p) {return ((uint64_t)yi_get32(p)<<32)|yi_get32(p+4);}
static inline void yi_header(uint8_t* p,uint32_t size,uint32_t flags,uint64_t pts,uint64_t seq) {
 yi_put32(p,0x59494155);yi_put32(p+4,size);yi_put32(p+8,flags);yi_put32(p+12,1);
 yi_put64(p+16,pts);yi_put64(p+24,seq);
}
static inline int yi_valid(const uint8_t* p,size_t size) {
 return size>=YI_AU_HEADER && yi_get32(p)==0x59494155 && yi_get32(p+12)==1
  && yi_get32(p+4)<=YI_AU_MAX && yi_get32(p+4)==size-YI_AU_HEADER;
}
#endif
