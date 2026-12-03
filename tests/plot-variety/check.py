#!/usr/bin/env python3
"""Temporary changes of a feature's variety alone (same feature type).

Runs on the shared host fixture (tests/support/fixture.py). The fixture's
setFeatureType stand-in doesn't clamp a variety to the art's range; the
range check under test is the one in the real CvPlot::setTempFeatureType.
A negative control removes that variety clause from the real function and
confirms that the checks then fail.
"""
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "support"))
import fixture

checks = r'''
int main(){
 int const durations[]={1,2,5};int const varieties[]={0,1,5};int cases=0;
 for(int f=0;f<3;++f)for(int b=0;b<3;++b)for(int a=0;a<3;++a)for(int c=0;c<3;++c)
 for(int d=0;d<3;++d)for(int d2=0;d2<3;++d2)for(int age=0;age<durations[d];++age){
  CvMap map;PlotTempChangeMap& m=map.getPlotTempChangeMap();CvPlot& p=map.plots[0];
  FeatureTypes const eFeature=static_cast<FeatureTypes>(f);
  int const base=varieties[b],first=varieties[a],second=varieties[c];
  p.feature=eFeature;p.variety=base;
  p.setTempFeatureType(eFeature,first,durations[d]);
  bool active=(first!=base);
  assert(p.variety==first&&m.getTempFeatureTimer(p)==(active?durations[d]:0));
  for(int step=0;step<age;++step)m.update(p);
  int remaining=(active?durations[d]-age:0);
  p.setTempFeatureType(eFeature,second,durations[d2]);
  if(active&&second==base)remaining=0;          // asked for the original: ended
  else if(second!=(active?first:base))remaining=durations[d2]; // a new change
  // (otherwise the request names what is already there and nothing happens)
  assert(p.feature==eFeature&&m.getTempFeatureTimer(p)==remaining);
  assert(p.variety==(remaining>0?(active&&second==first?first:second):base));
  if(remaining>0){std::pair<FeatureTypes,int> saved=m.getRealFeatureType(p);assert(saved.first==eFeature&&saved.second==base);}
  for(int tick=1;tick<=remaining;++tick){m.update(p);assert(p.feature==eFeature);assert(m.getTempFeatureTimer(p)==remaining-tick);}
  assert(p.variety==base&&m.getTempFeatureTimer(p)==0);
  m.update(p);assert(p.variety==base);
  assert(p.terrain==TERRAIN_1&&p.bonus==BONUS_1&&p.improvement==IMPROVEMENT_1&&p.route==ROUTE_1);
  for(int k=0;k<5;++k)if(k!=1)assert(p.changes[k]==0);
  ++cases;
 }
 // Requests outside the art's range of varieties are not variety changes
 for(int f=0;f<3;++f)for(int b=0;b<3;++b){
  int const requests[]={-2,-1,64};
  for(int n=0;n<3;++n){CvMap map;PlotTempChangeMap& m=map.getPlotTempChangeMap();CvPlot& p=map.plots[0];
   p.feature=static_cast<FeatureTypes>(f);p.variety=varieties[b];
   p.setTempFeatureType(p.feature,requests[n],5);
   assert(p.variety==varieties[b]&&m.getTempFeatureTimer(p)==0&&p.changes[1]==0);++cases;
  }
 }
 int const emptyRequests[]={-1,0,1,99};
 for(int n=0;n<4;++n){CvMap map;PlotTempChangeMap& m=map.getPlotTempChangeMap();CvPlot& p=map.plots[0];
  p.feature=NO_FEATURE;p.variety=0;p.setTempFeatureType(NO_FEATURE,emptyRequests[n],5);
  assert(p.feature==NO_FEATURE&&p.variety==0&&m.getTempFeatureTimer(p)==0&&p.changes[1]==0);++cases;
 }
 assert(fixtureErrors()==0);
 std::cout<<cases<<" temporary feature-variety sequences passed\n";
 return 0;
}
'''
GUARD = ('if (eFeature != getFeatureType() ||\n\t\t(eFeature != NO_FEATURE && iVariety >= 0 && iVariety != getFeatureVariety() &&\n'
         '\t\tiVariety < GC.getInfo(eFeature).getArtInfo()->getNumVarieties()))')

if __name__ == "__main__":
    fixture.run(checks)
    # Negative control: without the variety clause, the checks must fail.
    source = (fixture.DLL / "CvPlot.cpp").read_text(encoding="latin-1")
    assert GUARD in source
    original_read = Path.read_text
    def mutated(self, *args, **kwargs):
        text = original_read(self, *args, **kwargs)
        if self.name == "CvPlot.cpp":
            text = text.replace(GUARD, 'if (eFeature != getFeatureType())')
        return text
    Path.read_text = mutated
    try:
        try:
            fixture.run(checks)
        except subprocess.CalledProcessError:
            print('Negative control detected: type-only-guard')
        else:
            raise SystemExit('Negative control NOT detected')
    finally:
        Path.read_text = original_read
