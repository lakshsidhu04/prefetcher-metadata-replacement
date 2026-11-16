}
int main(){
  int fails=0; auto chk=[&](bool c,const char* m){ if(!c){printf("FAIL %s\n",m);++fails;} };
  const uint32_t M=16;
  TrainingEntry& t=training_table[5]; t.valid=true; t.pc=5;
  chk(filter_train(t,100,200,M,true),"init conf 8 trains");
  chk(g_fstats.sampler_inserts==1,"inserted");
  filter_train(t,100,200,M,true); chk(g_fstats.sampler_hits==1,"hit"); chk(t.reuse_conf==9 && t.pattern_conf==9,"both inc");
  filter_train(t,100,300,M,true); chk(t.pattern_conf==8 && t.reuse_conf==10,"pattern dec");
  for(int i=0;i<20;i++) filter_train(t,100000+i*7919,1,M,true);
  int r=t.reuse_conf; filter_train(t,100,300,M,true); chk(t.reuse_conf==r-1,"far reuse dec");
  chk(filter_pattern_ok(5),"filter off -> always ok");
  g_filter=true; t.pattern_conf=7; chk(!filter_pattern_ok(5),"pattern gate blocks"); t.pattern_conf=8; chk(filter_pattern_ok(5),"pattern gate allows");
  chk(filter_pattern_ok(77),"unowned PC allowed");
  TrainingEntry& u=training_table[6]; u.valid=true; u.pc=6; u.reuse_conf=15; u.pattern_conf=8;
  uint32_t s0=hs_set_index(1); uint64_t found[9]; int n=0; for(uint64_t x=2; n<9; ++x) if(hs_set_index(x*1000003)==s0) found[n++]=x*1000003;
  filter_train(u,1,2,M,true); for(int i=0;i<7;i++) filter_train(u,found[i],2,M,true);
  int before=u.reuse_conf; uint64_t ev=g_fstats.sampler_unreused_evictions; filter_train(u,found[7],2,M,true);
  chk(g_fstats.sampler_unreused_evictions==ev+1,"evicted one"); chk(u.reuse_conf==before-1,"unreused eviction dec owner");
  uint64_t h=g_fstats.sampler_hits; filter_train(u,1,2,M,true); chk(g_fstats.sampler_hits==h,"LRU victim was oldest");
  /* reused entry evicted: no decrement */
  filter_train(u,found[0],2,M,true); /* may hit or miss */
  uint64_t ins0=g_fstats.sampler_inserts; for(int i=0;i<40000;i++) filter_train(u,(uint64_t)i*104729+77,1,4096,true);
  double frac=double(g_fstats.sampler_inserts-ins0)/40000; printf("insert fraction at 4096 entries: %.4f (expect ~0.25)\n",frac); chk(frac>0.23&&frac<0.27,"prob");
  t.reuse_conf=15; conf_inc(t.reuse_conf); chk(t.reuse_conf==15,"sat hi"); t.reuse_conf=0; conf_dec(t.reuse_conf); chk(t.reuse_conf==0,"sat lo");
  t.reuse_conf=3; uint64_t bl=g_fstats.reuse_blocked; chk(!filter_train(t,999999999,1,M,true),"blocked"); chk(g_fstats.reuse_blocked==bl+1,"blocked count");
  printf("fails=%d\n",fails); return fails!=0; }
