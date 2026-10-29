// ARMv5 Linux kuser atomic helpers, available since Linux 2.6.12.
#include <stdint.h>
static uint32_t cas4(volatile uint32_t*p,uint32_t a,uint32_t b) {
  int (*cmp)(uint32_t,uint32_t,volatile uint32_t*)=(void*)0xffff0fc0;
  void (*barrier)(void)=(void*)0xffff0fa0;
  uint32_t old;
  do {old=*p;barrier();if(old!=a)return old;}while(cmp(a,b,p)!=0);
  barrier();return a;
}
uint32_t cas(volatile uint32_t*,uint32_t,uint32_t) __asm__("__sync_val_compare_and_swap_4");
uint32_t cas(volatile uint32_t*p,uint32_t a,uint32_t b){return cas4(p,a,b);}
uint32_t swap(volatile uint32_t*,uint32_t) __asm__("__sync_lock_test_and_set_4");
uint32_t swap(volatile uint32_t*p,uint32_t v){uint32_t a;do{a=*p;}while(cas4(p,a,v)!=a);return a;}
uint32_t add(volatile uint32_t*,uint32_t) __asm__("__sync_fetch_and_add_4");
uint32_t add(volatile uint32_t*p,uint32_t v){uint32_t a;do{a=*p;}while(cas4(p,a,a+v)!=a);return a;}
uint8_t cas1(volatile uint8_t*,uint8_t,uint8_t) __asm__("__sync_val_compare_and_swap_1");
uint8_t cas1(volatile uint8_t*p,uint8_t a,uint8_t b){volatile uint32_t*w=(void*)((uintptr_t)p&~3u);unsigned shift=((uintptr_t)p&3)*8;uint32_t old,n;uint8_t x;do{old=*w;x=(old>>shift)&255;if(x!=a)return x;n=(old&~(255u<<shift))|((uint32_t)b<<shift);}while(cas4(w,old,n)!=old);return a;}
uint8_t swap1(volatile uint8_t*,uint8_t) __asm__("__sync_lock_test_and_set_1");
uint8_t swap1(volatile uint8_t*p,uint8_t v){uint8_t a;do{a=*p;}while(cas1(p,a,v)!=a);return a;}
