#!/usr/bin/env python3
"""Check the real Windows path body of CvDatabaseManager against minimal
API and type declarations, and run it against imitated Windows calls.

1. Syntax and types: catches incomplete type and string-width mistakes that
   the portable database harness cannot see, because it replaces the path
   function. The string classes carry the constructors, conversions and
   operators that CvString.h declares, not permissive stand-ins.
2. Behaviour: the body runs with imitations of the Windows calls it makes.
   This establishes which folders it asks for, in which order, that the
   name it returns is the UTF-8 spelling of the UTF-16 path, and what it
   reports when a step fails.

Not a Windows runtime test or ABI check. The real WideCharToMultiByte is not
called here; the imitation follows its documented contract for CP_UTF8.
What Windows answers in each case is taken from its documentation.
"""
import pathlib, subprocess, tempfile
root=pathlib.Path(__file__).resolve().parents[1]
source=(root/'CvGameCoreDLL/CvDatabaseManager.cpp').read_text()
assert source.startswith('#include "CvGameCoreDLL.h"\n')
assert '#include "CvGame.h"' in source
# XANA: 12-16-2026 UTF-8 database connection (Claude)
body=source[source.index('static CvString toUTF8(CvWString const& szWide)'):]
# XANA: 12-21-2026 The archive file (Claude)
assert 'CvString CvDatabaseManager::getLocationForFile(CvString& szFailure, bool bMakeFolder)\n{' in body
header=(root/'CvGameCoreDLL/CvDatabaseManager.h').read_text()
assert header.count('\tCvString getLocationForFile(CvString& szFailure, bool bMakeFolder);\n')==1
# XANA: 12-21-2026 The archive file (Claude)
prelude=r'''
#include <string>
#include <vector>
#include <cstddef>
#include <cstdio>
#define __stdcall
#define WINAPI
#define MAX_PATH 260
#define SUCCEEDED(x) ((x)>=0)
#define ERROR_ALREADY_EXISTS 183
#define ERROR_ACCESS_DENIED 5
#define ERROR_PATH_NOT_FOUND 3
#define CP_UTF8 65001
typedef wchar_t wchar;
// As declared in CvString.h. The narrowing constructor is explicit there, and
// neither class converts implicitly to the other's character pointer.
class CvWString : public std::wstring { public:
 CvWString() {} CvWString(const std::string& s) { Copy(s.c_str()); }
 CvWString(const CvWString& s):std::wstring(s) {}
 CvWString(const char* s) { Copy(s); } CvWString(const wchar* s) { if (s) assign(s); }
 CvWString(const std::wstring& s):std::wstring(s) {}
 void Copy(const char* s) { clear(); while(s && *s) push_back(static_cast<unsigned char>(*s++)); }
 const wchar* GetCString() const { return c_str(); }
 operator const wchar*() const { return c_str(); }
};
inline CvWString operator+( const CvWString& s, const CvWString& t) { return (std::wstring&)s + (std::wstring&)t; }
inline CvWString operator+( const CvWString& s, const wchar* t) { return (std::wstring&)s + std::wstring(t); }
inline CvWString operator+( const wchar* s, const CvWString& t) { return std::wstring(s) + std::wstring(t); }
class CvString : public std::string { public:
 CvString() {} CvString(int iLen) { reserve(static_cast<size_t>(iLen)); }
 CvString(const char* s) { operator=(s); } CvString(const std::string& s):std::string(s) {}
 explicit CvString(const std::wstring& s);
 operator const char*() const { return c_str(); }
 const CvString& operator=(const char* s) { if (s) assign(s); else clear(); return *this; }
 const CvString& operator=(const std::string& s) { assign(s.c_str()); return *this; }
 const char* GetCString() const { return c_str(); }
};
typedef long HRESULT; typedef int BOOL; typedef unsigned long DWORD; typedef unsigned int UINT;
typedef void* HWND; typedef void* HANDLE; typedef void* HMODULE;
typedef const wchar_t* LPCWSTR; typedef const char* LPCSTR; typedef char* LPSTR; typedef BOOL* LPBOOL;
typedef void* LPSECURITY_ATTRIBUTES;
typedef void (*FARPROC)();
HMODULE LoadLibraryA(const char*); FARPROC GetProcAddress(HMODULE,const char*);
BOOL FreeLibrary(HMODULE); DWORD GetLastError();
int WideCharToMultiByte(UINT,DWORD,LPCWSTR,int,LPSTR,int,LPCSTR,LPBOOL);
// XANA: 12-21-2026 (Claude) No GC, no game and no mod name: the archive's
// folder is a fixed one, and the body could not ask for any of them here.
class CvDatabaseManager { public: CvString getLocationForFile(CvString& szFailure, bool bMakeFolder); };
'''
# The imitated machine. Each function follows the contract of the call it
# stands for, as far as getLocationForFile depends on it.
# XANA: 12-21-2026 The archive file (Claude)
machine=r'''
#include <cassert>
#include <cstring>
#include <cwchar>
#include <iostream>
// What the machine is like
static bool g_shell=true,g_kernel=true,g_folderCall=true,g_createCall=true,g_convert=true;
static HRESULT g_folderResult=0;                                 // the answer of SHGetFolderPathW
static int g_denyAt=-1;                                          // the CreateDirectoryW call, counted from 0, that is denied
static std::wstring g_documents; static std::vector<std::wstring> g_made,g_files;
// What the function did on it
static int g_shellHeld=0,g_kernelHeld=0,g_kernelLoads=0; static std::vector<std::wstring> g_asked; static std::string g_failure;
// GetLastError is good for the call that has just failed. Every call that
// succeeds leaves STALE behind, so that a code which is read too late shows.
static DWORD const STALE=99999; static DWORD g_error=0;
static int g_shellTag,g_kernelTag;
HMODULE LoadLibraryA(const char* name)
{ if(!std::strcmp(name,"shell32.dll")) { if(!g_shell) { g_error=126; return NULL; } g_shellHeld++; g_error=STALE; return &g_shellTag; }
  if(!std::strcmp(name,"kernel32.dll")) { g_kernelLoads++; if(!g_kernel) { g_error=126; return NULL; } g_kernelHeld++; g_error=STALE; return &g_kernelTag; }
  assert(!"an unexpected library"); return NULL; }
BOOL FreeLibrary(HMODULE h) { if(h==&g_shellTag) g_shellHeld--; else if(h==&g_kernelTag) g_kernelHeld--; else assert(!"freed a handle it did not load"); g_error=STALE; return 1; }
// SHGetFolderPathW. A call that fails may have written to the buffer all the
// same; here it always has, so that a caller who ignores the answer is caught.
static HRESULT folderPath(HWND window,int csidl,HANDLE token,DWORD flags,wchar_t* out)
{ assert(window==NULL&&csidl==5&&token==NULL&&flags==0&&g_shellHeld==1); assert(g_documents.size()<MAX_PATH);
  std::wmemcpy(out,g_documents.c_str(),g_documents.size()+1); g_error=STALE; return g_folderResult; }
static bool has(std::vector<std::wstring> const& v,std::wstring const& p) { for(size_t i=0;i<v.size();i++) if(v[i]==p) return true; return false; }
// The Documents folder without the separator that the root of a drive ends with
static std::wstring documents() { std::wstring d(g_documents); if(!d.empty()&&d[d.size()-1]==L'\\') d.erase(d.size()-1); return d; }
// CreateDirectoryW makes one folder, in a folder that exists: here Documents
// and what has been made in it. Every call is recorded with its argument.
static BOOL createDirectory(LPCWSTR path,LPSECURITY_ATTRIBUTES sa)
{ assert(path!=NULL&&sa==NULL&&g_kernelHeld==1); std::wstring const p(path); g_asked.push_back(p);
  if(static_cast<int>(g_asked.size())-1==g_denyAt) { g_error=ERROR_ACCESS_DENIED; return 0; }
  std::wstring const parent(p.substr(0,p.find_last_of(L'\\')));
  if(parent!=documents()&&!has(g_made,parent)) { g_error=ERROR_PATH_NOT_FOUND; return 0; }  // no folder to make it in (a file is none)
  if(has(g_made,p)||has(g_files,p)) { g_error=ERROR_ALREADY_EXISTS; return 0; }            // the answer for a file of that name too
  g_made.push_back(p); g_error=STALE; return 1; }
DWORD GetLastError() { return g_error; }
FARPROC GetProcAddress(HMODULE h,const char* name)
{ if(h==&g_shellTag&&!std::strcmp(name,"SHGetFolderPathW")) { if(!g_folderCall) { g_error=127; return NULL; } g_error=STALE; return reinterpret_cast<FARPROC>(&folderPath); }
  if(h==&g_kernelTag&&!std::strcmp(name,"CreateDirectoryW")) { if(!g_createCall) { g_error=127; return NULL; } g_error=STALE; return reinterpret_cast<FARPROC>(&createDirectory); }
  assert(!"an unexpected function"); return NULL; }
// UTF-16 to UTF-8. A unit of a surrogate pair is combined with its partner,
// as on Windows, where wchar_t has 16 bits.
static std::string utf8(const wchar_t* in)
{ std::string s;
  for(;*in;in++)
  { unsigned long c=static_cast<unsigned long>(*in);
    if(c>=0xD800&&c<=0xDBFF&&in[1]>=0xDC00&&in[1]<=0xDFFF) { c=0x10000+((c-0xD800)<<10)+(static_cast<unsigned long>(in[1])-0xDC00);in++; }
    if(c<0x80) s+=static_cast<char>(c);
    else if(c<0x800) { s+=static_cast<char>(0xC0|(c>>6));s+=static_cast<char>(0x80|(c&0x3F)); }
    else if(c<0x10000) { s+=static_cast<char>(0xE0|(c>>12));s+=static_cast<char>(0x80|((c>>6)&0x3F));s+=static_cast<char>(0x80|(c&0x3F)); }
    else { s+=static_cast<char>(0xF0|(c>>18));s+=static_cast<char>(0x80|((c>>12)&0x3F));s+=static_cast<char>(0x80|((c>>6)&0x3F));s+=static_cast<char>(0x80|(c&0x3F)); } }
  return s; }
// CP_UTF8 with the whole NUL-terminated string (cchWideChar -1): flags and the
// two default-character arguments must be 0. With cbMultiByte 0 it returns
// the size needed, the NUL included, and writes nothing; otherwise it
// writes, or returns 0 if the buffer is too small.
int WideCharToMultiByte(UINT cp,DWORD flags,LPCWSTR in,int count,LPSTR out,int size,LPCSTR def,LPBOOL used)
{ assert(cp==CP_UTF8&&flags==0&&count==-1&&def==NULL&&used==NULL&&in!=NULL);
  if(!g_convert) { g_error=1113; return 0; }
  std::string const s(utf8(in));
  int const need=static_cast<int>(s.size())+1;
  if(size==0) { assert(out==NULL); g_error=STALE; return need; }
  if(size<need) { g_error=122; return 0; }
  std::memcpy(out,s.c_str(),static_cast<size_t>(need)); g_error=STALE; return need; }
static std::string run(bool make=true)
{ g_asked.clear(); g_error=0; g_kernelLoads=0; size_t const made=g_made.size();
  CvDatabaseManager m; CvString failure("left over from an earlier call");
  std::string const r=m.getLocationForFile(failure,make); g_failure=failure;
  assert(g_shellHeld==0&&g_kernelHeld==0);                        // every library is released, on every way out
  assert(r.empty()!=g_failure.empty());                           // a path or a reason, never both, never neither
  assert(make||(g_kernelLoads==0&&g_asked.empty()&&g_made.size()==made)); // not asked to make folders: kernel32 is not even loaded
  assert(g_failure.size()<=40);                                   // a reason is short and printable ASCII
  for(size_t i=0;i<g_failure.size();i++) assert(g_failure[i]>=32&&g_failure[i]<=126);
  return r; }
// No path, this reason, this many folders asked for before it, and with none
// asked for none made. No byte of the Documents path is in the reason: the
// folders of the refusals in main are spelled with characters that no reason
// has (Q, W, Z, B, J, a colon, the separator and what lies beyond ASCII), so
// that any part of a path in a reason would show.
static void refused(const char* reason,size_t asked,bool make=true)
{ size_t const made=g_made.size(); std::string const r=run(make);
  if(!r.empty()||g_failure!=reason||g_asked.size()!=asked||(asked==0&&g_made.size()!=made))
  { std::cout<<"expected: "<<reason<<" after "<<asked<<" calls; got: "<<g_failure<<" / "<<r<<" / "<<g_asked.size()<<" calls\n"; assert(!"wrong refusal"); }
  assert(g_failure.find_first_of(utf8(g_documents.c_str()))==std::string::npos); }
int main()
{
 std::wstring const tail(L"\\My Games\\CvGameArchive\\CvGameArchive.sqlite"); assert(tail.size()==44);
 // An ordinary profile: the UTF-8 name is the same characters.
 g_documents=L"C:\\Users\\Player\\Documents";
 std::string const ordinary("C:\\Users\\Player\\Documents\\My Games\\CvGameArchive\\CvGameArchive.sqlite");
 assert(run()==ordinary);
 // Two calls: "My Games", then "CvGameArchive" in it. Nothing above them.
 assert(g_asked.size()==2&&g_asked[0]==L"C:\\Users\\Player\\Documents\\My Games"&&g_asked[1]==L"C:\\Users\\Player\\Documents\\My Games\\CvGameArchive");
 assert(g_made==g_asked);
 // Both folders exist already: the same two calls, no obstacle, nothing new.
 assert(run()==ordinary&&g_asked.size()==2&&g_made==g_asked);
 // Not asked to make folders: the same path and no call (run looks at that),
 assert(run(false)==ordinary);
 // XANA: 12-21-2026 (Claude) Every answer that is not below 0 is a success, as before this step: S_FALSE (1) with a path.
 g_folderResult=1;assert(run(false)==ordinary);g_folderResult=0;
 // also where the folders do not exist and could not be made.
 g_documents=L"C:\\Users\\Guest\\Documents";g_kernel=false;g_createCall=false;g_denyAt=0;
 assert(run(false)=="C:\\Users\\Guest\\Documents\\My Games\\CvGameArchive\\CvGameArchive.sqlite"&&g_made.size()==2);
 g_kernel=true;g_createCall=true;g_denyAt=-1;
 // Beyond ASCII, in UTF-16 units: u-umlaut (C3 BC in UTF-8), Cyrillic zhe
 // (D0 96), a CJK character (E6 96 87) and a die face, U+1F3B2, as its
 // surrogate pair D83C DFB2 (F0 9F 8E B2). The path that is returned has
 // those bytes, and Windows is asked for the folders in UTF-16, unchanged.
 unsigned int const beyond[]={0x00FC,0x0416,0x6587,0xD83C,0xDFB2};
 g_documents=L"D:\\Profile ";for(int i=0;i<5;i++) g_documents+=static_cast<wchar_t>(beyond[i]);g_documents+=L"\\Docs";
 assert(run()=="D:\\Profile \xC3\xBC\xD0\x96\xE6\x96\x87\xF0\x9F\x8E\xB2\\Docs\\My Games\\CvGameArchive\\CvGameArchive.sqlite");
 assert(g_asked.size()==2&&g_asked[0]==g_documents+L"\\My Games"&&g_asked[1]==g_documents+L"\\My Games\\CvGameArchive");
 assert(run(false)=="D:\\Profile \xC3\xBC\xD0\x96\xE6\x96\x87\xF0\x9F\x8E\xB2\\Docs\\My Games\\CvGameArchive\\CvGameArchive.sqlite");
 // Documents on a network share: nothing of the share's own path is asked for.
 g_documents=L"\\\\server\\share\\Docs";
 assert(run()=="\\\\server\\share\\Docs\\My Games\\CvGameArchive\\CvGameArchive.sqlite");
 assert(g_asked.size()==2&&g_asked[0]==L"\\\\server\\share\\Docs\\My Games"&&g_asked[1]==L"\\\\server\\share\\Docs\\My Games\\CvGameArchive");
 // Documents is the root of a drive, which Windows names with its separator.
 g_documents=L"D:\\";
 assert(run()=="D:\\My Games\\CvGameArchive\\CvGameArchive.sqlite");
 assert(g_asked.size()==2&&g_asked[0]==L"D:\\My Games"&&g_asked[1]==L"D:\\My Games\\CvGameArchive");
 assert(run(false)=="D:\\My Games\\CvGameArchive\\CvGameArchive.sqlite");
 g_documents=L"D:/";                                              // the other separator, should Windows ever write it
 assert(run(false)=="D:\\My Games\\CvGameArchive\\CvGameArchive.sqlite");
 // The length: the file's path with "-journal" (8) behind it has to stay
 // below MAX_PATH. The tail has 44 characters, so Documents may have 207.
 g_documents=L"E:\\"+std::wstring(203,L'a');
 assert(run().size()==250&&g_asked.size()==2);                    // 206 + 44, one below the longest
 g_documents+=L'a';
 assert(run().size()==251&&g_asked.size()==2);                    // 207 + 44, and 259 with the journal: the longest that is taken
 g_documents=L"Q:\\"+std::wstring(205,L'W');
 refused("path too long, 252 characters",0);                     // 208 + 44, and 260 with the journal: no folder is made,
 refused("path too long, 252 characters",0,false);               // and none is needed to find that out
 // XANA: 12-21-2026 (Claude) The longest Documents that Windows can name fills the buffer of MAX_PATH units: 259 and the NUL.
 g_documents=L"Q:\\"+std::wstring(256,L'W');
 refused("path too long, 303 characters",0);                     // 259 + 44; a shorter buffer would be written beyond its end
 // The limit counts UTF-16 units. Not bytes: a CJK character is 1 unit and 3 bytes.
 g_documents=L"E:\\"+std::wstring(204,static_cast<wchar_t>(0x6587));
 assert(run().size()==3+3*204+44&&g_asked.size()==2);             // 207 units, 659 bytes
 // Not characters: one beyond U+FFFF is a surrogate pair, 2 units and 4 bytes.
 std::wstring pairs;for(int i=0;i<102;i++) { pairs+=static_cast<wchar_t>(0xD83C);pairs+=static_cast<wchar_t>(0xDFB2); }
 g_documents=L"E:\\"+pairs;
 assert(run().size()==3+4*102+44&&g_asked.size()==2);             // 207 units in 105 characters: taken
 g_documents=L"Q:\\W"+pairs;
 refused("path too long, 252 characters",0);                     // 208 units in 106 characters: too long
 // No path rather than a wrong one, each time with the step and what
 // Windows answered. Before the folders, and so also when none is to be made:
 std::wstring secret(L"Q:\\WQ");for(int i=0;i<5;i++) secret+=static_cast<wchar_t>(beyond[i]);secret+=L"\\BJ";
 g_documents=secret;
 for(int i=0;i<2;i++)
 { bool const make=(i==0);
   g_shell=false;refused("shell32, error 126",0,make);g_shell=true;                     // shell32 cannot be loaded
   g_folderCall=false;refused("shell32, error 127",0,make);g_folderCall=true;           // or has no SHGetFolderPathW
   g_folderResult=static_cast<HRESULT>(-2147467259L);                                   // E_FAIL: there is no Documents folder,
   refused("Documents, error 0x80004005",0,make);                                       // whatever the buffer holds
   g_folderResult=static_cast<HRESULT>(-2147024882L);refused("Documents, error 0x8007000E",0,make);g_folderResult=0;
   g_documents=L"";refused("Documents, error 0x00000000",0,make);g_documents=secret;    // success, and no path
   g_convert=false;refused("UTF-8, error 1113",0,make);g_convert=true; }                // the path cannot be converted
 // Only when folders are to be made:
 g_kernel=false;refused("kernel32, error 126",0);g_kernel=true;                         // kernel32 cannot be loaded
 g_createCall=false;refused("kernel32, error 127",0);g_createCall=true;                 // or has no CreateDirectoryW
 g_denyAt=0;refused("folder 1, error 5",1);                                             // "My Games" is denied: stop there
 g_denyAt=1;refused("folder 2, error 5",2);g_denyAt=-1;                                 // "CvGameArchive" is denied
 // A success after a refusal: the reason is gone, and the folder that was denied is made.
 assert(!run().empty()&&g_failure.empty()&&g_asked.size()==2&&g_made.back()==secret+L"\\My Games\\CvGameArchive");
 // "My Games" is a file. Windows says "already exists" of it as of a folder,
 // and "CvGameArchive" cannot be made in a file.
 g_documents=L"Q:\\WZ";g_files.push_back(L"Q:\\WZ\\My Games");
 refused("folder 2, error 3",2);
 // "CvGameArchive" is a file: "already exists" again, and this function
 // cannot tell. It returns the path; opening the file is what fails then.
 g_documents=L"F:\\Docs";g_files.push_back(L"F:\\Docs\\My Games\\CvGameArchive");
 assert(run()=="F:\\Docs\\My Games\\CvGameArchive\\CvGameArchive.sqlite"&&g_asked.size()==2);
 std::cout<<"path body ran against the imitated Windows calls\n";
}
'''
# XANA: 12-21-2026 The archive file (Claude)
with tempfile.TemporaryDirectory(prefix='sqlite-winpath-') as td:
 d=pathlib.Path(td)
 p=d/'path.cpp';p.write_text(prelude+'#line 1 "getLocationForFile"\n'+body)
 strict=['g++','-std=c++03','-pedantic-errors','-Wall','-Wextra']
 # XANA: 12-21-2026 (Claude) The DLL is built with /W4 /WX, so no warning passes here either.
 subprocess.run(strict+['-Wconversion','-Wsign-conversion','-Wshadow','-Wformat=2','-Werror','-fsyntax-only',str(p)],check=True)
 print('Windows path-body C++03 syntax/type check passed (stub APIs; no Windows runtime validation)')
 r=d/'run.cpp';r.write_text(prelude+'#line 1 "getLocationForFile"\n'+body+'#line 1 "machine"\n'+machine)
 # XANA: 12-21-2026 (Claude) A local that is read before it is set holds bytes of 0xFE then, not what the stack
 # happened to hold. GCC 12 and later; an older compiler runs the test without it.
 fill=['-ftrivial-auto-var-init=pattern']
 if subprocess.run(['g++']+fill+['-x','c++','-fsyntax-only','-'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode: fill=[]
 subprocess.run(strict+fill+['-Wno-unused-parameter','-g','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',str(r),'-o',str(d/'run')],check=True)
 subprocess.run([str(d/'run')],check=True,cwd=d)
print('Windows path-body behaviour check passed (UTF-16 folders in, UTF-8 file name out; imitated Windows calls)')
# XANA: 12-16-2026 UTF-8 database connection (Claude)
