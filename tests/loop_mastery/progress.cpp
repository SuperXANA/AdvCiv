#include "CvLoopMastery.h"
#include <iostream>
#include <cassert>
#include <algorithm>
using namespace LoopMastery;
using namespace std;
set<string> required;
static long countPaths;
static const Outcome outcomes[]={NEUTRAL, LOSS, FORFEIT, OTHER_WIN, REQUIRED_WIN, REQUIRED_WIN, REQUIRED_WIN};
static const char * const labels[]={"","","","","C","D","Q"};
static void rec(int depth,Progress const& orig,string hist=string(),string ever=string(),bool strict=false){
    countPaths++;
    if(depth==0) return;
    for(int i=0;i<7;++i){
        Progress p(orig);
        bool valid=p.apply(outcomes[i],labels[i],required);
        assert(valid);
        string next= i==0 ? hist : (i<4 ? "" : hist+labels[i]);
        string collected=ever+labels[i];
        set<char> all(collected.begin(),collected.end());
        string tail;
        for(string::const_reverse_iterator it=next.rbegin();it!=next.rend();++it){
            if(tail.find(*it)!=string::npos)break;
            tail=*it+tail;
        }
        bool strictNext=strict || tail.size()==3;
        assert(p.bStrictAward==strictNext && p.bCollectionAward==(all.size()==3));
        assert(p.aszRun.size()==tail.size() && p.collected.size()==all.size());
        for(size_t j=0;j<tail.size();j++) assert(p.aszRun[j]==string(1,tail[j]));
        for(set<char>::const_iterator it=all.begin();it!=all.end();++it) assert(p.collected.count(string(1,*it))==1);
        rec(depth-1,p,next,collected,strictNext);
    }
}
int main(){
    required.insert("C");required.insert("D");required.insert("Q");
    rec(7,Progress());
    cout<<"Validated "<<countPaths<<" states, all paths of length 0-7 incl neutral, loss, forfeiture and nonrequired win."<<endl;
    set<string> x,y; x.insert("C");x.insert("D");y.insert("Q");y.insert("D");Progress p;
    assert(p.apply(REQUIRED_WIN,"C",x));
    assert(!p.apply(REQUIRED_WIN,"Q",y) && !p.bStrictAward && !p.bCollectionAward);
    Progress a;
    assert(a.apply(REQUIRED_WIN,"C",required));
    assert(a.apply(REQUIRED_WIN,"D",required));
    assert(a.apply(REQUIRED_WIN,a.aszRun.front(),required));
    assert(a.aszRun.size()==2 && a.aszRun[0]=="D" && a.aszRun[1]=="C");
    cout << "PASS changed requirements refused and aliased repeat preserved." << endl;
}
