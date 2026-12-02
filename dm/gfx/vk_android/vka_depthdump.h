// PEANUTS: diagnostic depth-aspect copy sizes and statistics; no rendering policy.
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <math.h>
#include <float.h>
// VkFormat values; depth copies of combined depth/stencil formats exclude stencil.
static inline unsigned vkdd_bpb(unsigned f) {
 switch(f) {case 124:case 128:return 2;case 125:case 126:case 129:case 130:return 4;default:return 0;}
}
typedef struct { uint64_t n, zero, one, bad; double min, max; } vkdd_stats;
static inline vkdd_stats vkdd_scan(unsigned format,const void *data,size_t len) {
 vkdd_stats s={.min=DBL_MAX,.max=-DBL_MAX};unsigned bpb=vkdd_bpb(format);
 if(!bpb || len%bpb || (!data && len))return (vkdd_stats){0};
 const uint8_t *p=data;s.n=len/bpb;
 for(size_t i=0;i<s.n;i++,p+=bpb) {
  double d;if(format==124 || format==128) {uint16_t v;memcpy(&v,p,2);d=v/65535.;}
  else if(format==125 || format==129) {uint32_t v;memcpy(&v,p,4);d=(v&0xffffff)/16777215.;}
  else {float v;memcpy(&v,p,4);d=v;}
  if(!isfinite(d)){s.bad++;continue;}if(d<s.min)s.min=d;if(d>s.max)s.max=d;
  s.zero+=d==0;s.one+=d==1;
 }
 if(!s.n || s.n==s.bad)s.min=s.max=0;return s;
}

// One explicitly scheduled capture, after a valid game image reaches the present thread.
static inline int vkdd_due(uint64_t frame,int target,int ready,int *fired) {
 if(*fired || target<=0 || !ready || frame<(uint64_t)target)return 0;*fired=1;return 1;
}
