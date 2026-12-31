// Offline Guillotine pre-flop rollout table, cards 4 * rank + suit.
#include <cstdio>
#include <cstdint>
#include <random>
#include <algorithm>
#include <array>
using namespace std;
int strt[8192],top[8192], hi[8192];
void init(){
 for(int m=1;m<8192;m++){
   int n=m;
   for(int i=0;i<5 && n;i++){
     int h=31-__builtin_clz(n);
     top[m]|=h << (16-4*i);
     n^=1<<h;
   }
   hi[m]=top[m]>>16;
   if((m&0x100f)==0x100f)strt[m]=3;
   for(int j=4;j<13;j++) if(((m>>(j-4))&31)==31)strt[m]=j;
 }
}
struct H {
 int s[4]={},a=0,b=0,c=0,d=0;
 inline void add(int x){
   int y=1<<(x/4); s[x%4]|=y;
   d|=c&y; c|=b&y;b|=a&y;a|=y;
 }
 int score() const {
   for(int f:s)if(__builtin_popcount(f)>=5){
     if(strt[f])return (8<<24)+(strt[f]<<16);
     return (5<<24)+top[f];  // no full house/quads with 5 suited out of <=7
   }
   if(d)return (7<<24)+(hi[d]<<16)+(hi[a^d]<<12);
   if(c && (b^(1<<hi[c])))return (6<<24)+(hi[c]<<16)+(hi[b^(1<<hi[c])]<<12);
   if(strt[a])return (4<<24)+(strt[a]<<16);
   if(c)return (3<<24)+(hi[c]<<16)+((top[a^c]>>4)&0xff00);
   if(!b)return top[a];
   if((b&(b-1))==0)return (1<<24)+(hi[b]<<16)+((top[a^b]>>4)&0xfff0);
   int first=hi[b], second=hi[b^(1<<first)];
   return (2<<24)+(first<<16)+(second<<12)+(hi[a^(1<<first)^(1<<second)]<<8);
 }
 int with(int i) const {H h=*this; h.add(i);return h.score();}
 int with(int i,int j)const {H h=*this;h.add(i);h.add(j);return h.score();}
};
int idx(int x,int y){
 if(x/4<y/4)swap(x,y);
 if(x%4==y%4)swap(x,y);
 return (x/4)*13+y/4;
}
int main(int argc,char**argv){
 init();int n=atoi(argv[1]);
 if(!n){int k;while(scanf("%d",&k)==1){H h;while(k--){int c;scanf("%d",&c);h.add(c);}printf("%d\n",h.score());}return 0;}
 static long long sums[169][169],cnt[169][169];
 mt19937_64 gen(314159u+atoi(argv[2]));
 for(int i=0;i<n;i++){
   int cards[9]; uint64_t used=0;
   for(int&x:cards){
     do{x=gen()%52;}while(used&(1ULL<<x));
     used|=1ULL<<x;
   }
   int a=cards[0],b=cards[1],c=cards[2],d=cards[3];
   int doomed=4;
   for(int k=5;k<9;k++)if(cards[k]/4>cards[doomed]/4)doomed=k;
   H cut;for(int k=4;k<9;k++)if(k!=doomed)cut.add(cards[k]);
   H all=cut;all.add(cards[doomed]);
   int u=cut.with(a,b),v=cut.with(c,d);
   int ua=max(all.with(a),all.with(b)),va=max(all.with(c),all.with(d));
   bool sa=(ua>>16)>(u>>16),sb=(va>>16)>(v>>16);
   if(sa!=sb){u=sa?ua:all.with(a,b);v=sb?va:all.with(c,d);}
   int x=idx(a,b),y=idx(c,d),w=(u>v)*2+(u==v);
   sums[x][y]+=w;sums[y][x]+=2-w;cnt[x][y]+=2;cnt[y][x]+=2;
 }
 for(int x=0;x<169;x++)for(int y=0;y<169;y++)printf("%lld %lld\n",sums[x][y],cnt[x][y]);
}
