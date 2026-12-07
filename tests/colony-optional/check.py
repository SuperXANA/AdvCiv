"""Compile the actual colony pass-two reader with a registry stand-in."""

import argparse
from pathlib import Path
import subprocess, tempfile, os

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--typed-negative-control', type=Path,
                    help='CvInfo_Civilization.cpp from before typed validation')
# XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
parser.add_argument('--defaults-negative-control', type=Path,
                    help='CvInfo_Civilization.cpp from before default inheritance')
# XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
args=parser.parse_args()
root=Path(__file__).resolve().parents[2]
fixed=(root/'CvGameCoreDLL/CvInfo_Civilization.cpp').read_text()
old='bool CvLeaderHeadInfo::readPass2(CvXMLLoadUtility* pXML)\n{\n pXML->SetInfoIDFromChildXmlVal(m_iDerivativeLeader, \"DerivativeLeader\");\n return true;\n}'
get=(root/'CvGameCoreDLL/CvXMLLoadUtilityGet.cpp').read_text()
def method(text,signature):
    start=text.index(signature)
    end=text.index('\n}',start)+2
    return text[start:end]
reader=method(get,'bool CvXMLLoadUtility::GetChildXmlValByName(std::string&')
global_reader=method(get,'void CvXMLLoadUtility::SetGlobalTypeFromChildXmlVal(')
prefix=r'''
#include <cassert>
#include <cstring>
#include <iostream>
#include <string>
// XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
#include <vector>
// XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
typedef char TCHAR;
enum LeaderHeadTypes {NO_LEADER=-1, LEADER_BARBARIAN, LEADER_ALEXANDER,
                      LEADER_ASOKA, LEADER_AUGUSTUS, LEADER_MODULE};
int diagnostics=0;
// XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
bool registryReady = true;
// XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
#define FAssertMsg(cond,msg) do {if(!(cond))++diagnostics;}while(0)
#define FErrorMsg(msg) do {++diagnostics;}while(0)
struct CvString:std::string {
 CvString(){}
 CvString(char const* s):std::string(s){}
 bool IsEmpty()const{return empty();}
 operator char const*()const{return c_str();}
};
struct FXml {bool present;std::string text;bool child;};
struct XMLInterface {
 bool SetToChildByTagName(FXml* x,char const* name){assert(std::string(name)=="DerivativeLeader");x->child=x->present;return x->present;}
 void SetToParent(FXml* x){assert(x->child);x->child=false;}
} xmlInterface;
struct DLL {XMLInterface* getXMLIFace(){return &xmlInterface;}} dll;
DLL* gDLL=&dll;
void assignDefault(std::string& r,char const* s){r=s?s:"";}
bool SafeGetLastNodeValue(FXml* x,std::string& r,char const*){assert(x->child);r=x->text;return true;}
int lookup(std::string const& s){
 if(s=="LEADER_BARBARIAN")return LEADER_BARBARIAN;
 if(s=="LEADER_ALEXANDER" || s=="TECH_MEDITATION")return LEADER_ALEXANDER;
 if(s=="LEADER_AUGUSTUS")return LEADER_AUGUSTUS;
 if(s=="LEADER_MODULE")return LEADER_MODULE;
 if(s=="TECH_RAILROAD")return 80;
 if(s!="NONE")++diagnostics;
 return -1;
}
struct Info {
 char const* name;
 char const* getType()const{return name;}
};
struct Globals {
 int getNumLeaderHeadInfos()const{return 5;}
 Info const& getInfo(LeaderHeadTypes leader)const{
  static Info const leaders[]={{"LEADER_BARBARIAN"},{"LEADER_ALEXANDER"},
                              {"LEADER_ASOKA"},{"LEADER_AUGUSTUS"},{"LEADER_MODULE"}};
  assert(leader>=0 && leader<getNumLeaderHeadInfos());
  return leaders[leader];
 }
} GC;
struct CvXMLLoadUtility {
 struct Data {bool bAssertMandatory;} data;
 Data* m;FXml* m_pFXml;CvString szAssertMsg;
 CvXMLLoadUtility(FXml& xml,bool mandatory):m(&data),m_pFXml(&xml){data.bAssertMandatory=mandatory;}
 bool SkipToNextVal(){return true;}
 bool GetChildXmlValByName(std::string& r,TCHAR const* name,char const* def);
 void SetGlobalTypeFromChildXmlVal(int& r,TCHAR const* name,bool info);
 // XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
 static int FindInInfoClass(TCHAR const* s){assert(registryReady);return lookup(s);}
 // XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
 static int getGlobalEnumFromString(TCHAR const* s){return lookup(s);}
 template<typename T,bool is_enum=false>struct InfoIDFromChild;
 template<typename T>struct InfoIDFromChild<T,false>{
  static void set(CvXMLLoadUtility& kUtil,T& tValue,TCHAR const* szName){
   kUtil.SetGlobalTypeFromChildXmlVal(static_cast<int&>(tValue),szName,true);
  }
 };
 template<typename T>void SetInfoIDFromChildXmlVal(T& tResult,TCHAR const* szName){
  InfoIDFromChild<T>::set(*this,tResult,szName);
 }
};
struct CvLeaderHeadInfo {
 int m_iDerivativeLeader;
 bool readPass2(CvXMLLoadUtility*);
 // XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
 bool bDefaults;
 bool isDefaultsType() const { return bDefaults; }
 std::vector<CvString> m_aszExtraXMLforPass3;
 void readDefault(CvXMLLoadUtility* pXML);
 void copyDefault(CvLeaderHeadInfo const& kOther);
 // XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
};
'''
main=r'''
void apply(CvLeaderHeadInfo& info,char const* key,bool mandatory){
 FXml xml;xml.present=key!=NULL;xml.text=key?key:"";xml.child=false;
 CvXMLLoadUtility util(xml,mandatory);
 assert(info.readPass2(&util));assert(!xml.child);
}
void applyOptional(CvLeaderHeadInfo& info,int tag,bool mandatory){
 char const* values[]={NULL,"","NONE","LEADER_BARBARIAN","LEADER_AUGUSTUS"};
 apply(info,values[tag],mandatory);
}
int expected(int old,int tag){if(tag==0 || tag==1)return old;if(tag==2)return -1;if(tag==3)return 0;return 3;}
// XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
#ifdef COLONY_DEFAULTS
int checkDefaults();
#endif
// XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
int main(){
 int const before[]={-1,0,1,3};int cases=0;
 for(int mandatory=0;mandatory<2;++mandatory)
 for(int p=0;p<4;++p)
 for(int first=0;first<5;++first)
 for(int second=0;second<5;++second){
  diagnostics=0;CvLeaderHeadInfo info;info.m_iDerivativeLeader=before[p];
  applyOptional(info,first,mandatory!=0);
  assert(info.m_iDerivativeLeader==expected(before[p],first));
  applyOptional(info,second,mandatory!=0);
  assert(info.m_iDerivativeLeader==expected(expected(before[p],first),second));
  assert(diagnostics==0);++cases;
 }
 assert(cases==200);std::cout<<cases<<" optional two-pass/module sequences passed\n";
 int typedCases=0;
 char const* bad[]={"TECH_MEDITATION","TECH_RAILROAD","LEADER_UNKNOWN","leader_alexander"};
 for(int mandatory=0;mandatory<2;++mandatory)
 for(int k=0;k<4;++k){
  CvLeaderHeadInfo info;info.m_iDerivativeLeader=NO_LEADER;
  diagnostics=0;
  apply(info,"LEADER_MODULE",mandatory!=0);
  assert(info.m_iDerivativeLeader==LEADER_MODULE);
  assert(diagnostics==0);
  apply(info,bad[k],mandatory!=0);
  if(info.m_iDerivativeLeader!=NO_LEADER){
   std::cerr<<"Invalid leader category retained: "<<bad[k]<<"\n";
   return 1;
  }
  assert(diagnostics==1);
  apply(info,"LEADER_ALEXANDER",mandatory!=0);
  assert(info.m_iDerivativeLeader==LEADER_ALEXANDER);
  ++typedCases;
 }
 std::cout<<typedCases<<" typed rejection/recovery sequences passed\n";
 // XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
#ifdef COLONY_DEFAULTS
 return checkDefaults();
#endif
 // XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
}
'''
# XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
defaults_main = r'''
void readDefault(CvLeaderHeadInfo& info, char const* key)
{
 FXml xml;
 xml.present = key != NULL;
 xml.text = key ? key : "";
 xml.child = false;
 CvXMLLoadUtility util(xml, true);
 info.readDefault(&util);
 assert(!xml.child);
}

int checkDefaults()
{
 // The unregistered default row and the copy both run before leader lookup works.
 registryReady = false;
 CvLeaderHeadInfo defaults;
 defaults.bDefaults = true;
 readDefault(defaults, "LEADER_MODULE");
 CvLeaderHeadInfo inherited;
 inherited.bDefaults = false;
 inherited.m_iDerivativeLeader = NO_LEADER;
 inherited.copyDefault(defaults);
 readDefault(inherited, "LEADER_AUGUSTUS"); // An ordinary first pass reads no default.
 registryReady = true;
 diagnostics = 0;
 apply(inherited, NULL, true);
 if (inherited.m_iDerivativeLeader != LEADER_MODULE)
 {
  std::cerr << "Omitted colony leader did not inherit the forward default.\n";
  return 1;
 }
 apply(inherited, "LEADER_BARBARIAN", true);
 apply(inherited, NULL, true);
 assert(inherited.m_iDerivativeLeader == LEADER_BARBARIAN);
 apply(inherited, "NONE", true);
 apply(inherited, "", true);
 assert(inherited.m_iDerivativeLeader == NO_LEADER);

 CvLeaderHeadInfo explicitLeader;
 explicitLeader.m_iDerivativeLeader = NO_LEADER;
 explicitLeader.copyDefault(defaults);
 apply(explicitLeader, "LEADER_ALEXANDER", true);
 apply(explicitLeader, NULL, true);
 assert(explicitLeader.m_iDerivativeLeader == LEADER_ALEXANDER);

 CvLeaderHeadInfo cleared;
 cleared.m_iDerivativeLeader = NO_LEADER;
 cleared.copyDefault(defaults);
 apply(cleared, "NONE", true);
 apply(cleared, NULL, true);
 assert(cleared.m_iDerivativeLeader == NO_LEADER);
 assert(diagnostics == 0);
 std::cout << "Colony default inheritance and module overrides passed.\n";
 return 0;
}
'''

def marked_block(code, description):
    marker = '// XANA: 12-07-2026 ' + description + ' (ChatGPT)'
    sections = code.split(marker)
    return sections[1] if len(sections) == 3 else ''

def defaults_fixture(code):
    capture = marked_block(code, 'Capture the colony leader default in pass one')
    copy = marked_block(code, 'Copy the pending colony leader default')
    return (
        'void CvLeaderHeadInfo::readDefault(CvXMLLoadUtility* pXML) { (void)pXML;'
        + capture + '}\n'
        + 'void CvLeaderHeadInfo::copyDefault(CvLeaderHeadInfo const& kOther) { (void)kOther;'
        + copy + '}\n' + defaults_main
    )
# XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
with tempfile.TemporaryDirectory() as tmp:
 p=Path(tmp)
 versions=[('fixed',fixed),('optional-negative',old)]
 if args.typed_negative_control:
  versions.append(('typed-negative',args.typed_negative_control.read_text()))
 # XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
 if args.defaults_negative_control:
  versions.append(('defaults-negative',args.defaults_negative_control.read_text()))
 # XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
 for name,code in versions:
  source=prefix+reader+'\n'+global_reader+'\n'+method(code,'bool CvLeaderHeadInfo::readPass2(')+main
  # XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
  if name in ('fixed', 'defaults-negative'):
   source='#define COLONY_DEFAULTS\n'+source+defaults_fixture(code)
  # XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
  (p/'check.cpp').write_text(source)
  for sanitize in ([False,True] if name=='fixed' else [False]):
   flags=['-fsanitize=address,undefined','-g'] if sanitize else []
   subprocess.run(['g++','-std=c++03','-fno-exceptions','-Wall','-Wextra','-Werror','-pedantic']+flags+[str(p/'check.cpp'),'-o',str(p/'check')],check=True)
   r=subprocess.run([str(p/'check')],text=True,capture_output=True,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=0',UBSAN_OPTIONS='halt_on_error=1'))
   if name=='optional-negative':
    assert r.returncode!=0 and 'diagnostics==0' in r.stderr,r.stderr
    print('Original reader reproduces optional-tag assertion at stored index zero')
   elif name=='typed-negative':
    assert r.returncode==1 and 'Invalid leader category retained: TECH_MEDITATION' in r.stderr,r.stderr
    print('Previous reader accepts a technology ID as the same-index leader')
   # XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
   elif name=='defaults-negative':
    assert r.returncode==1 and 'Omitted colony leader did not inherit the forward default.' in r.stderr,r.stderr
    print('Previous reader loses the colony preference on a default template')
   # XANA: 12-07-2026 Exercise colony leader default templates (ChatGPT)
   else:
    assert r.returncode==0,r.stderr
    print(('ASan/UBSan: ' if sanitize else 'C++03: ')+r.stdout.strip())
