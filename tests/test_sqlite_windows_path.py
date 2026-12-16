#!/usr/bin/env python3
"""Check the real Windows path body of CvDatabaseManager against minimal
API and type declarations, and run it against imitated Windows calls.

1. Syntax and types: catches incomplete type and string-width mistakes that
   the portable database harness cannot see, because it replaces the path
   function. The string classes carry the constructors, conversions and
   operators that CvString.h declares, not permissive stand-ins.
2. Behaviour: the body runs with imitations of the five Windows calls it
   makes. This establishes which folders it asks for, in which order, and
   that the name it returns is the UTF-8 spelling of the UTF-16 path.

Not a Windows runtime test or ABI check. The real WideCharToMultiByte is not
called here; the imitation follows its documented contract for CP_UTF8.
"""
import pathlib, subprocess, tempfile
root=pathlib.Path(__file__).resolve().parents[1]
source=(root/'CvGameCoreDLL/CvDatabaseManager.cpp').read_text()
assert source.startswith('#include "CvGameCoreDLL.h"\n')
assert '#include "CvGame.h"' in source
# XANA: 12-16-2026 UTF-8 database connection (Claude)
body=source[source.index('static CvString toUTF8(CvWString const& szWide)'):]
assert 'CvString CvDatabaseManager::getLocationForFile()' in body
prelude=r'''
#include <string>
#include <vector>
#include <cstddef>
#define __stdcall
#define WINAPI
#define MAX_PATH 260
#define SUCCEEDED(x) ((x)>=0)
#define ERROR_ALREADY_EXISTS 183
#define ERROR_ACCESS_DENIED 5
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
class CvGame { public: bool isGameMultiPlayer() const; CvWString const& getName(); };
class ModName { public: char const* getName()const; };
class Globals { public: ModName const& getModName()const; CvGame& getGame()const; };
extern Globals GC;
class CvDatabaseManager { public: CvString getLocationForFile(); };
'''
# The imitated machine. Each function follows the contract of the call it
# stands for, as far as getLocationForFile depends on it.
machine=r'''
#include <cassert>
#include <cstring>
#include <iostream>
static bool g_shell=true,g_kernel=true,g_folderCall=true,g_createCall=true,g_folderOK=true,g_convert=true,g_multi=false;
static int g_shellHeld=0,g_kernelHeld=0,g_denyAt=-1;
static std::wstring g_documents,g_game; static std::vector<std::wstring> g_made,g_asked; static DWORD g_error=0;
static int g_shellTag,g_kernelTag;
HMODULE LoadLibraryA(const char* name)
{ if(!std::strcmp(name,"shell32.dll")) { if(!g_shell) return NULL; g_shellHeld++; return &g_shellTag; }
  if(!std::strcmp(name,"kernel32.dll")) { if(!g_kernel) return NULL; g_kernelHeld++; return &g_kernelTag; }
  assert(!"an unexpected library"); return NULL; }
BOOL FreeLibrary(HMODULE h) { if(h==&g_shellTag) g_shellHeld--; else if(h==&g_kernelTag) g_kernelHeld--; else assert(!"freed a handle it did not load"); return 1; }
static HRESULT folderPath(HWND,int csidl,HANDLE,DWORD flags,wchar_t* out)
{ assert(csidl==5&&flags==0); if(!g_folderOK) return -1; assert(g_documents.size()<MAX_PATH); std::wmemcpy(out,g_documents.c_str(),g_documents.size()+1); return 0; }
static BOOL createDirectory(LPCWSTR path,LPSECURITY_ATTRIBUTES sa)
{ assert(sa==NULL); std::wstring const p(path); g_asked.push_back(p);
  if(static_cast<int>(g_asked.size())-1==g_denyAt) { g_error=ERROR_ACCESS_DENIED; return 0; }
  for(size_t i=0;i<g_made.size();i++) if(g_made[i]==p) { g_error=ERROR_ALREADY_EXISTS; return 0; }
  g_made.push_back(p); return 1; }
DWORD GetLastError() { return g_error; }
FARPROC GetProcAddress(HMODULE h,const char* name)
{ if(h==&g_shellTag&&!std::strcmp(name,"SHGetFolderPathW")) return g_folderCall?reinterpret_cast<FARPROC>(&folderPath):NULL;
  if(h==&g_kernelTag&&!std::strcmp(name,"CreateDirectoryW")) return g_createCall?reinterpret_cast<FARPROC>(&createDirectory):NULL;
  assert(!"an unexpected function"); return NULL; }
// CP_UTF8 with the whole NUL-terminated string (cchWideChar -1): flags and the
// two default-character arguments must be 0. With cbMultiByte 0 it returns
// the size needed, the NUL included, and writes nothing; otherwise it
// writes, or returns 0 if the buffer is too small. A unit of a surrogate pair
// is combined with its partner, as on Windows, where wchar_t has 16 bits.
int WideCharToMultiByte(UINT cp,DWORD flags,LPCWSTR in,int count,LPSTR out,int size,LPCSTR def,LPBOOL used)
{ assert(cp==CP_UTF8&&flags==0&&count==-1&&def==NULL&&used==NULL&&in!=NULL);
  if(!g_convert) return 0;
  std::string s;
  for(;*in;in++)
  { unsigned long c=static_cast<unsigned long>(*in);
    if(c>=0xD800&&c<=0xDBFF&&in[1]>=0xDC00&&in[1]<=0xDFFF) { c=0x10000+((c-0xD800)<<10)+(static_cast<unsigned long>(in[1])-0xDC00);in++; }
    if(c<0x80) s+=static_cast<char>(c);
    else if(c<0x800) { s+=static_cast<char>(0xC0|(c>>6));s+=static_cast<char>(0x80|(c&0x3F)); }
    else if(c<0x10000) { s+=static_cast<char>(0xE0|(c>>12));s+=static_cast<char>(0x80|((c>>6)&0x3F));s+=static_cast<char>(0x80|(c&0x3F)); }
    else { s+=static_cast<char>(0xF0|(c>>18));s+=static_cast<char>(0x80|((c>>12)&0x3F));s+=static_cast<char>(0x80|((c>>6)&0x3F));s+=static_cast<char>(0x80|(c&0x3F)); } }
  int const need=static_cast<int>(s.size())+1;
  if(size==0) { assert(out==NULL); return need; }
  if(size<need) return 0;
  std::memcpy(out,s.c_str(),static_cast<size_t>(need)); return need; }
Globals GC; static ModName g_mod; static CvGame g_theGame; static CvWString g_gameName;
ModName const& Globals::getModName()const { return g_mod; } CvGame& Globals::getGame()const { return g_theGame; }
char const* ModName::getName()const { return "AdvCiv"; }
bool CvGame::isGameMultiPlayer()const { return g_multi; }
CvWString const& CvGame::getName() { g_gameName=g_game; return g_gameName; }
static std::string run()
{ g_asked.clear(); CvDatabaseManager m; std::string const r=m.getLocationForFile();
  assert(g_shellHeld==0&&g_kernelHeld==0);                        // every library is released, on every way out
  return r; }
int main()
{
 // An ASCII profile: the UTF-8 name is the same characters.
 g_documents=L"C:\\Users\\Xana\\Documents";
 assert(run()=="C:\\Users\\Xana\\Documents\\My Games\\AdvCiv\\CvGameDatabase.sqlite");
 // Every folder on the way, outermost first, without the bare drive.
 const wchar_t* expected[]={L"C:\\Users",L"C:\\Users\\Xana",L"C:\\Users\\Xana\\Documents",L"C:\\Users\\Xana\\Documents\\My Games",
   L"C:\\Users\\Xana\\Documents\\My Games\\AdvCiv",L"C:\\Users\\Xana\\Documents\\My Games\\AdvCiv\\"};
 assert(g_asked.size()==6); for(int i=0;i<6;i++) assert(g_asked[static_cast<size_t>(i)]==expected[i]);
 // Folders that exist already are no obstacle.
 assert(run()=="C:\\Users\\Xana\\Documents\\My Games\\AdvCiv\\CvGameDatabase.sqlite");
 // A profile and a game name beyond ASCII: u-umlaut (2 bytes in UTF-8),
 // Cyrillic (2), a CJK character (3) and a die face written as the surrogate
 // pair D83C DFB2 (4). Windows is asked for the folders in UTF-16, unchanged.
 g_documents=L"D:\\J\u00fcrgen\\\u0414\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u044b";g_multi=true;
 g_game=L"\u6587\u660e ";g_game+=static_cast<wchar_t>(0xD83C);g_game+=static_cast<wchar_t>(0xDFB2);
 std::string const utf8=run();
 assert(utf8=="D:\\J\xC3\xBCrgen\\\xD0\x94\xD0\xBE\xD0\xBA\xD1\x83\xD0\xBC\xD0\xB5\xD0\xBD\xD1\x82\xD1\x8B\\My Games\\AdvCiv\\CvGameDatabase-MP_\xE6\x96\x87\xE6\x98\x8E \xF0\x9F\x8E\xB2.sqlite");
 assert(g_asked.size()==5&&g_asked[0]==L"D:\\J\u00fcrgen"&&g_asked[1]==g_documents&&g_asked[4]==g_documents+L"\\My Games\\AdvCiv\\");
 g_multi=false;
 // No database location rather than a wrong one:
 g_convert=false;assert(run().empty());g_convert=true;            // the path cannot be converted
 g_shell=false;assert(run().empty());g_shell=true;                // shell32 is missing
 g_folderCall=false;assert(run().empty());g_folderCall=true;      // or has no SHGetFolderPathW
 g_folderOK=false;assert(run().empty());g_folderOK=true;          // no Documents folder
 g_kernel=false;assert(run().empty());g_kernel=true;              // kernel32 cannot be loaded
 g_createCall=false;assert(run().empty());g_createCall=true;      // or has no CreateDirectoryW
 g_documents=L"E:\\Locked\\Documents";
 g_denyAt=1;assert(run().empty());assert(g_asked.size()==2);g_denyAt=-1; // a folder cannot be created: stop there
 assert(!run().empty());
 std::cout<<"path body ran against the imitated Windows calls\n";
}
'''
with tempfile.TemporaryDirectory(prefix='sqlite-winpath-') as td:
 d=pathlib.Path(td)
 p=d/'path.cpp';p.write_text(prelude+'#line 1 "getLocationForFile"\n'+body)
 strict=['g++','-std=c++03','-pedantic-errors','-Wall','-Wextra']
 subprocess.run(strict+['-fsyntax-only',str(p)],check=True)
 print('Windows path-body C++03 syntax/type check passed (stub APIs; no Windows runtime validation)')
 r=d/'run.cpp';r.write_text(prelude+'#line 1 "getLocationForFile"\n'+body+'#line 1 "machine"\n'+machine)
 subprocess.run(strict+['-Wno-unused-parameter','-g','-fsanitize=address,undefined','-fno-sanitize-recover=undefined',str(r),'-o',str(d/'run')],check=True)
 subprocess.run([str(d/'run')],check=True,cwd=d)
print('Windows path-body behaviour check passed (UTF-16 folders in, UTF-8 file name out; imitated Windows calls)')
# XANA: 12-16-2026 UTF-8 database connection (Claude)
