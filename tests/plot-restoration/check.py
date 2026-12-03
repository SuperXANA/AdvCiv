#!/usr/bin/env python3
"""Repeated temporary changes on one layer keep and restore the first original.

Runs on the shared host fixture (tests/support/fixture.py): the real
temporary setters and the real expiry pass, on engine stand-ins.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
import fixture

checks = r'''
int current(CvPlot const& p,int k) {
 switch(k) { case 0:return p.terrain;case 1:return p.feature;case 2:return p.bonus;case 3:return p.improvement;default:return p.route; }
}
void direct(CvPlot& p,int k,int v) {
 switch(k) { case 0:p.terrain=static_cast<TerrainTypes>(v);break;case 1:p.feature=static_cast<FeatureTypes>(v);break;case 2:p.bonus=static_cast<BonusTypes>(v);break;case 3:p.improvement=static_cast<ImprovementTypes>(v);break;default:p.route=static_cast<RouteTypes>(v); }
}
void temp(CvPlot& p,int k,int v,int turns,int variety) {
 switch(k) {case 0:p.setTempTerrainType(static_cast<TerrainTypes>(v),turns);break;case 1:p.setTempFeatureType(static_cast<FeatureTypes>(v),variety,turns);break;case 2:p.setTempBonusType(static_cast<BonusTypes>(v),turns);break;case 3:p.setTempImprovementType(static_cast<ImprovementTypes>(v),turns);break;default:p.setTempRouteType(static_cast<RouteTypes>(v),turns);}
}
int original(PlotTempChangeMap const& m,CvPlot const& p,int k) {
 switch(k){case 0:return m.getRealTerrainType(p);case 1:return m.getRealFeatureType(p).first;case 2:return m.getRealBonusType(p);case 3:return m.getRealImprovementType(p);default:return m.getRealRouteType(p);}
}
int timer(PlotTempChangeMap const& m,CvPlot const& p,int k) {
 switch(k){case 0:return m.getTempTerrainTimer(p);case 1:return m.getTempFeatureTimer(p);case 2:return m.getTempBonusTimer(p);case 3:return m.getTempImprovementTimer(p);default:return m.getTempRouteTimer(p);}
}
int main(){
 int durations[]={1,2,5};int count=0,ended=0;
 for(int k=0;k<5;++k)for(int base=(k==0?0:-1);base<=2;++base)for(int first=(k==0?0:-1);first<=2;++first)for(int second=(k==0?0:-1);second<=2;++second) {
  if(first==base||second==first)continue;
  for(int d=0;d<3;++d)for(int d2=0;d2<3;++d2)for(int age=0;age<durations[d];++age) {
   CvMap map;PlotTempChangeMap& m=map.getPlotTempChangeMap();CvPlot& p=map.plots[0];CvPlot& q=map.plots[1];
   direct(p,k,base);p.variety=(base==-1?0:1);int baseVariety=p.variety;
   temp(p,k,first,durations[d],2);assert(original(m,p,k)==base);
   for(int turn=0;turn<age;++turn)m.update(p);
   assert(current(p,k)==first);
   temp(p,k,second,durations[d2],3);
   /* On the terrain layer, and on the feature layer when the original was
      "no feature", asking for the original back ends the change at once.
      (A feature request that names the original type with another variety
      is a variety change and runs its course like any other.) */
   if(second==base&&(k==0||(k==1&&base==-1))){
    assert(current(p,k)==base);assert(timer(m,p,k)==0);
    if(k==1)assert(p.variety==baseVariety);
    m.update(p);assert(current(p,k)==base);
    ++count;++ended;continue;
   }
   assert(original(m,p,k)==base);assert(timer(m,p,k)==durations[d2]);
   if(k==1)assert(m.getRealFeatureType(p).second==baseVariety);
   for(int turn=1;turn<=durations[d2];++turn){
    m.update(p);assert(current(p,k)==(turn==durations[d2]?base:second));
    assert(timer(m,p,k)==durations[d2]-turn);
    for(int j=0;j<5;++j){assert(timer(m,q,j)==0);assert(current(q,j)==1);if(j!=k){assert(current(p,j)==1);assert(timer(m,p,j)==0);}}
   }
   if(k==1)assert(p.variety==baseVariety);
   m.update(p);assert(current(p,k)==base);
   ++count;
  }
 }
 assert(ended>0&&fixtureErrors()==0);
 std::cout<<count<<" repeated temporary-change/restoration sequences passed ("<<ended<<" ended early by a request for the original)\n";
 return 0;
}
'''
if __name__ == "__main__":
    fixture.run(checks)
