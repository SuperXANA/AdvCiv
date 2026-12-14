// Minimal stand-in for the AdvCiv precompiled header: just enough to
// syntax-check CvAIVectorMemory.cpp with g++ -std=c++98. Not part of the mod.
#pragma once
#ifndef STUB_PCH_H
#define STUB_PCH_H
#include <vector>
#include <map>
#include <algorithm>
#include <utility>
#include <cstdlib>
#include <cstddef>
typedef unsigned int uint;
typedef char TCHAR;
#define MAX_CHAR 127
#define BOOST_STATIC_ASSERT(x) typedef char static_assert_stub_##__LINE__[(x) ? 1 : -1]
#define FAssert(x) ((void)0)
#define FAssertBounds(lo, hi, x) ((void)0)
#define FErrorMsg(x) ((void)0)
namespace boost { class noncopyable { protected: noncopyable() {} ~noncopyable() {}
	private: noncopyable(noncopyable const&); noncopyable& operator=(noncopyable const&); }; }
#include "CvEnumMacros.h"
enum PlayerTypes { NO_PLAYER = -1, MAX_CIV_PLAYERS = 18, BARBARIAN_PLAYER = MAX_CIV_PLAYERS, MAX_PLAYERS };
enum TeamTypes { NO_TEAM = -1, BARBARIAN_TEAM = MAX_CIV_PLAYERS, MAX_CIV_TEAMS = BARBARIAN_TEAM, MAX_TEAMS };
// The realism block of the real CvEnums.h, extracted by check.sh
#include "MemoryEnum.gen.h" // likewise
#include "RealismEnums.gen.h"
// Every realism enum registered for traits must have NO_... and NUM_..._TYPES enumerators
#define STUB_CHECK_ENUM(Name, PREFIX) inline int stubCheck##Name() { Name##Types e = NO_ENUM_TYPE(PREFIX); (void)e; return NUM_ENUM_TYPES(PREFIX); }
STUB_CHECK_ENUM(Amity, AMITY) STUB_CHECK_ENUM(TrustLevel, TRUSTLEVEL)
STUB_CHECK_ENUM(MemoryFeature, MEMORY_FEATURE) STUB_CHECK_ENUM(AIMemoryContext, AI_MEMORY_CONTEXT)

inline int range(int iNum, int iLow, int iHigh) { return (iNum < iLow ? iLow : (iNum > iHigh ? iHigh : iNum)); }

class FDataStreamBase // In-memory buffer so that save/load round trips can be tested
{
public:
	FDataStreamBase() : m_iPos(0) {}
	void Write(int i) { m_aiData.push_back(i); }
	void Write(unsigned int u) { m_aiData.push_back((int)u); }
	void Write(bool b) { m_aiData.push_back(b ? 1 : 0); }
	void Read(int* pi) { *pi = m_aiData.at(m_iPos++); }
	void Read(unsigned int* pu) { *pu = (unsigned int)m_aiData.at(m_iPos++); }
	void Read(bool* pb) { *pb = (m_aiData.at(m_iPos++) != 0); }
	std::vector<int> m_aiData; size_t m_iPos;
};

class CvRandom
{
public:
	CvRandom() : m_ulSeed(0) {}
	void init(unsigned long ulSeed) { m_ulSeed = ulSeed; }
	unsigned short get(int iNum, TCHAR const* szMsg = NULL)
	{
		m_ulSeed = m_ulSeed * 1103515245ul + 12345ul;
		return (unsigned short)(((m_ulSeed >> 16) & 0x7fff) % (unsigned long)iNum);
	}
private:
	unsigned long m_ulSeed;
};

// Mirrors the subset of ScaledNum<2048,int> that the checked code uses
class scaled
{
public:
	scaled() : m_i(0) {}
	scaled(int i) : m_i(i * 2048) {}
	scaled(int iNum, int iDen) : m_i((int)(((long long)iNum * 2048) / iDen)) {}
	int round() const { return (m_i >= 0 ? (m_i + 1024) / 2048 : -((-m_i + 1024) / 2048)); }
	scaled abs() const { scaled r; r.m_i = (m_i < 0 ? -m_i : m_i); return r; }
	bool isNegative() const { return m_i < 0; }
	bool isPositive() const { return m_i > 0; }
	template<typename T> void increaseTo(T lo) { if (*this < lo) *this = lo; }
	template<typename T> void decreaseTo(T hi) { if (*this > hi) *this = hi; }
	template<typename L, typename H> void clamp(L lo, H hi) { increaseTo(lo); decreaseTo(hi); }
	static scaled fromDouble(double d) { scaled r; r.m_i = (int)(d * 2048 + (d > 0 ? 0.5 : -0.5)); return r; }
	scaled& operator*=(int i) { m_i *= i; return *this; }
	scaled operator+(int i) const { scaled r(*this); r.m_i += i * 2048; return r; }
	bool operator<(scaled r) const { return m_i < r.m_i; }
	bool operator>(scaled r) const { return m_i > r.m_i; }
	bool operator<(int i) const { return m_i < i * 2048; }
	bool operator>(int i) const { return m_i > i * 2048; }
	scaled& operator+=(scaled r) { m_i += r.m_i; return *this; }
	scaled& operator-=(scaled r) { m_i -= r.m_i; return *this; }
	scaled& operator*=(scaled r) { m_i = (int)(((long long)m_i * r.m_i) / 2048); return *this; }
	scaled& operator/=(scaled r) { m_i = (int)(((long long)m_i * 2048) / r.m_i); return *this; }
	scaled& operator/=(int i) { m_i /= i; return *this; }
	scaled operator-() const { scaled r; r.m_i = -m_i; return r; }
	scaled operator*(int i) const { scaled r(*this); r.m_i *= i; return r; }
	void write(FDataStreamBase* pStream) const { pStream->Write(m_i); }
	void read(FDataStreamBase* pStream) { pStream->Read(&m_i); }
	double getDouble() const { return m_i / 2048.0; }
private:
	int m_i;
};
inline scaled operator+(scaled a, scaled b) { a += b; return a; }
inline scaled operator-(scaled a, scaled b) { a -= b; return a; }
inline scaled operator*(scaled a, scaled b) { a *= b; return a; }
inline scaled operator/(scaled a, scaled b) { a /= b; return a; }
inline scaled operator-(int i, scaled b) { return scaled(i) - b; }
#define fixp(dConstExpr) scaled::fromDouble(dConstExpr)

#endif
