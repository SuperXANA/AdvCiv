// Civ4 interface doubles for the selected production definitions in production.inc.
#include <cerrno>
#include <climits>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include <map>
#include <string>
#include <vector>

static unsigned gChecks;
static unsigned gDiagnostics;

static void check(bool result, const char* text, int line)
{
    ++gChecks;
    if (!result)
    {
        std::fprintf(stderr, "FAIL: line %d: %s\n", line, text);
        std::exit(1);
    }
}

#define CHECK(expr) check((expr), #expr, __LINE__)
#define FAssertBounds(lo, hi, i) do { if ((i) < (lo) || (i) >= (hi)) ++gDiagnostics; } while (0)
#define SAFE_DELETE_ARRAY(p) do { delete[] (p); (p) = NULL; } while (0)
#define PROFILE_FUNC() ((void)0)

struct CvString : std::string
{
    CvString() {}
    CvString(const char* text) : std::string(text) {}
    const char* GetCString() const { return c_str(); }
    operator const char*() const { return c_str(); }
    static CvString format(const char* fmt, ...)
    {
        char text[1024];
        va_list args;
        va_start(args, fmt);
        vsnprintf(text, sizeof(text), fmt, args);
        va_end(args);
        return CvString(text);
    }
};

// Integer hundredths suffice for the chosen inputs and production scaling calls.
struct scaled
{
    int hundredths;
    scaled(int whole) : hundredths(whole * 100) {}
    int getPercent() const { return hundredths; }
    int round() const
    {
        return (hundredths < 0 ? hundredths - 50 : hundredths + 50) / 100;
    }
};
static scaled per100(int percent) { scaled result(0); result.hundredths = percent; return result; }
static bool operator!=(scaled left, int right) { return left.hundredths != right * 100; }
static scaled operator*(int value, scaled factor) { factor.hundredths *= value; return factor; }

enum WarUtilityAspectAITypes { NO_WARUTILITYASPECTAI = -1, LAST_TEST_ID = 127 };

struct AspectInfo
{
    std::string name;
    int percent;
    const char* getType() const { return name.c_str(); }
    int getAIWeight() const { return percent; }
};
struct Globals
{
    std::vector<AspectInfo> aspects;
    std::map<std::string, int> other;
    void add(const char* name, int percent)
    {
        AspectInfo row;
        row.name = name;
        row.percent = percent;
        aspects.push_back(row);
    }
    int getNumWarUtilityAspectAIInfos() const { return static_cast<int>(aspects.size()); }
    int getInfoTypeForString(const char* key, bool = false) const
    {
        for (int i = 0; i < getNumWarUtilityAspectAIInfos(); ++i)
            if (aspects[i].name == key)
                return i;
        std::map<std::string, int>::const_iterator it = other.find(key);
        return it == other.end() ? -1 : it->second;
    }
    const AspectInfo& getInfo(WarUtilityAspectAITypes id) const
    {
        CHECK(id >= 0 && id < getNumWarUtilityAspectAIInfos());
        return aspects[id];
    }
    CvString getCurrentXMLFile() const { return "offline-fixture.xml"; }
};
static Globals GC;

struct Node
{
    Node(const char* key, const char* data, Node* owner = NULL, size_t pos = 0)
        : tag(key), text(data), parent(owner), sibling(pos) {}
    ~Node() { for (size_t i = 0; i < children.size(); ++i) delete children[i]; }
    Node& add(const char* key, const char* data)
    {
        Node* child = new Node(key, data, this, children.size());
        children.push_back(child);
        return *child;
    }
    Node* find(const char* key) const
    {
        for (size_t i = 0; i < children.size(); ++i)
            if (children[i]->tag == key)
                return children[i];
        return NULL;
    }
    std::string tag;
    std::string text;
    Node* parent;
    size_t sibling;
    std::vector<Node*> children;
private:
    Node(const Node&);
    Node& operator=(const Node&);
};
struct FXml { Node* at; };
struct CvDLLXmlIFaceBase
{
    bool SetToChildByTagName(FXml* file, const char* tag)
    {
        Node* child = file->at->find(tag);
        if (!child) return false;
        file->at = child;
        return true;
    }
    bool SetToChild(FXml* file)
    {
        if (file->at->children.empty()) return false;
        file->at = file->at->children.front();
        return true;
    }
    bool SetToParent(FXml* file)
    {
        if (!file->at->parent) return false;
        file->at = file->at->parent;
        return true;
    }
    bool NextSibling(FXml* file)
    {
        Node* parent = file->at->parent;
        size_t next = file->at->sibling + 1;
        if (!parent || next >= parent->children.size()) return false;
        file->at = parent->children[next];
        return true;
    }
};
struct DLL
{
    CvDLLXmlIFaceBase parser;
    std::vector<std::string> diagnostics;
    CvDLLXmlIFaceBase* getXMLIFace() { return &parser; }
    void logMsg(const char*, const char* message) { diagnostics.push_back(message); }
};
static DLL gGameDLL;
static DLL* gDLL = &gGameDLL;
class CvXMLLoadUtility
{
public:
    CvXMLLoadUtility(Node& record) { xml.at = &record; }
    FXml* GetXML() { return &xml; }
    bool SkipToNextVal()
    {
        while (xml.at->tag == "#")
            if (!gDLL->parser.NextSibling(&xml)) return false;
        return true;
    }
    bool GetChildXmlValByName(std::string& value, const char* tag)
    {
        Node* node = xml.at->find(tag);
        value = node ? node->text : "";
        return node != NULL;
    }
    bool GetChildXmlValByName(int* value, const char* tag)
    {
        *value = 0; // A failed read must not be mistaken for a configured zero.
        Node* node = xml.at->find(tag);
        if (!node || node->text.empty()) return false;
        char* end = NULL;
        errno = 0;
        long parsed = std::strtol(node->text.c_str(), &end, 10);
        if (*end || errno || parsed < INT_MIN || parsed > INT_MAX) return false;
        *value = static_cast<int>(parsed);
        return true;
    }
private:
    FXml xml;
};

struct FDataStreamBase
{
    FDataStreamBase() : position(0) {}
    std::vector<std::string> tokens;
    size_t position;
    void Write(int value) { tokens.push_back(CvString::format("%d", value)); }
    void WriteString(const char* value) { tokens.push_back(value); }
    void Read(int* value) { *value = std::atoi(next().c_str()); }
    void ReadString(std::string& value) { value = next(); }
    const std::string& next()
    {
        CHECK(position < tokens.size());
        return tokens[position++];
    }
};
class CvLeaderHeadInfo
{
#include "storage.inc"
    WarUtilityAspectWeight* m_prWarUtilityAspects;
    CvLeaderHeadInfo& operator=(const CvLeaderHeadInfo&);
public:
    CvLeaderHeadInfo() : m_prWarUtilityAspects(NULL) {}
    CvLeaderHeadInfo(const CvLeaderHeadInfo& other);
    ~CvLeaderHeadInfo();
    bool getWarUtilityAspectWeight(int i, int& percent) const;
    void setWarUtilityAspectWeight(int i, int percent, bool explicitWeight);
    void read(CvXMLLoadUtility* xml);
    void readWarUtilityAspectWeights(CvXMLLoadUtility& xml, const char* tag, bool explicitWeight);
    void readWarUtilityAspectWeights(FDataStreamBase& stream);
    void writeWarUtilityAspectWeights(FDataStreamBase& stream) const;
};

struct TestUWAI { scaled aspectWeight(WarUtilityAspectAITypes) const; };
static TestUWAI gUWAI;
#define getUWAI() gUWAI
struct Cache {};
struct AgentUWAI
{
    Cache cache;
    Cache& getCache() { return cache; }
};
struct Player
{
    const CvLeaderHeadInfo* personality;
    AgentUWAI playerUWAI;
    int getID() const { return 1; }
    AgentUWAI& uwai() { return playerUWAI; }
};
static Player gAgent;
static Player gRival;
#define GET_PLAYER(id) (getPlayer(id))
#define kOurPersonality (*m_pAgentPlayer->personality)
#define eOurTeam 0
static Player& getPlayer(int id) { CHECK(id == 0); return gAgent; }

enum { MAJOR_CIV, KNOWN_POTENTIAL_ENEMY_OF };
template<int, int> struct PlayerIter
{
    PlayerIter(int) : done(false) {}
    bool hasNext() const { return !done; }
    void operator++() { done = true; }
    Player* operator->() { return &gRival; }
    bool done;
};
struct MilitaryAnalyst
{
    int getAgentPlayer() const { return 0; }
    bool isPartOfAnalysis(int id) const { return id == 1; }
};
struct Report
{
    Report() : muted(false) {}
    bool muted;
    mutable std::vector<std::string> lines;
    bool isMute() const { return muted; }
    const char* leaderName(int, int) const { return "rival"; }
};
class WarUtilityAspect
{
public:
    WarUtilityAspect(int id) : rawGeneral(0), rawRival(0), preCalls(0), rivalCalls(0),
        m_pMilitaryAnalyst(NULL), m_pAgentPlayer(NULL), m_pAgentCache(NULL), m_iU(0),
        aspectID(static_cast<WarUtilityAspectAITypes>(id)) {}
    int evaluate(const MilitaryAnalyst& analyst); // production
    int utility() const { return m_iU; }
    bool cleared() const { return !m_pMilitaryAnalyst && !m_pAgentPlayer && !m_pAgentCache; }
    int rawGeneral, rawRival, preCalls, rivalCalls;
    Report m_kReport;
private:
    const MilitaryAnalyst* m_pMilitaryAnalyst;
    Player* m_pAgentPlayer;
    Cache* m_pAgentCache;
    int m_iU;
    WarUtilityAspectAITypes aspectID;
    WarUtilityAspectAITypes xmlID() const { return aspectID; }
    bool concernsOnlyWarParties() const { return true; }
    const char* aspectName() const
    {
        return aspectID < 0 || aspectID >= GC.getNumWarUtilityAspectAIInfos()
            ? "" : GC.getInfo(aspectID).getType();
    }
    void reset(); // production
    void resetRival() {}
    int preEvaluate() { ++preCalls; return rawGeneral; }
    int evaluate(int) { ++rivalCalls; m_iU += rawRival; return rawRival; }
    void log(const char* fmt, ...) const
    {
        if (m_kReport.isMute()) return;
        char text[1024];
        va_list args;
        va_start(args, fmt);
        vsnprintf(text, sizeof(text), fmt, args);
        va_end(args);
        m_kReport.lines.push_back(text);
    }
};

#include "fixture.inc"
#include "production.inc"

static const char* const CASH = "WARUTILITYASPECTAI_GREED_FOR_CASH";
static const char* const VASSALS = "WARUTILITYASPECTAI_GREED_FOR_VASSALS";
static const char* const HIRED = "WARUTILITYASPECTAI_HIRED_HAND";
static const char* const AFFECTION = "WARUTILITYASPECTAI_AFFECTION";
static const char* const OTHER = "WARUTILITYASPECTAI_GREED_FOR_ASSETS";
static const int ABSENT = 9999;

static int id(const char* key)
{
    int result = GC.getInfoTypeForString(key);
    CHECK(result >= 0 && result < GC.getNumWarUtilityAspectAIInfos());
    return result;
}
static void expect(const CvLeaderHeadInfo& leader, int aspect, int value)
{
    int actual = ABSENT;
    CHECK(leader.getWarUtilityAspectWeight(aspect, actual) == (value != ABSENT));
    CHECK(actual == value);
}
static void record(const CvLeaderHeadInfo& leader, int cash, int vassals, int hired, int affection)
{
    expect(leader, id(CASH), cash);
    expect(leader, id(VASSALS), vassals);
    expect(leader, id(HIRED), hired);
    expect(leader, id(AFFECTION), affection);
    expect(leader, id(OTHER), ABSENT);
}
static void read(CvLeaderHeadInfo& leader, Node& node)
{
    CvXMLLoadUtility reader(node);
    leader.read(&reader);
    CHECK(reader.GetXML()->at == &node);
}
static Node& profile(Node& root, const char* type)
{
    for (size_t i = 0; i < root.children.size(); ++i)
    {
        Node* candidate = root.children[i]->find("Type");
        if (candidate && candidate->text == type) return *root.children[i];
    }
    CHECK(false);
    return root;
}
static int run(WarUtilityAspect& aspect, const CvLeaderHeadInfo& leader, int raw)
{
    gAgent.personality = &leader;
    aspect.rawGeneral = raw / 2;
    aspect.rawRival = raw - aspect.rawGeneral;
    int score = aspect.evaluate(MilitaryAnalyst());
    CHECK(score == aspect.utility());
    CHECK(aspect.cleared());
    return score;
}
static void contribution(const CvLeaderHeadInfo& leader, int aspectId, int raw, int expected)
{
    WarUtilityAspect aspect(aspectId);
    CHECK(run(aspect, leader, raw) == expected);
}
static void example(Node& node, const char* ignoreA, const char* ignoreB)
{
    CvLeaderHeadInfo leader;
    read(leader, node);
    for (int i = 0; i < GC.getNumWarUtilityAspectAIInfos(); ++i)
    {
        const std::string& key = GC.aspects[i].name;
        bool ignore = key == ignoreA || (ignoreB && key == ignoreB);
        expect(leader, i, ignore ? 0 : ABSENT);
        contribution(leader, i, 40, ignore ? 0 : 40);
    }
}

int main()
{
    loadAspectTable();
    GC.other["TECH_AGRICULTURE"] = id(CASH); // Reproduce an untyped in-range alias.
    GC.other["WARUTILITYASPECTAI_TEST_TOO_HIGH"] = 1000;
    Node examples("root", "");
    makeExamples(examples);
    example(profile(examples, "LEADER_EXAMPLE_SWEET_DREAMS"), CASH,
            "WARUTILITYASPECTAI_BELLICOSITY");
    example(profile(examples, "LEADER_EXAMPLE_NUL_MARLUK"),
            "WARUTILITYASPECTAI_LOATHING", HIRED);
    example(profile(examples, "LEADER_EXAMPLE_EQUESTRIAN"), "WARUTILITYASPECTAI_BELLICOSITY", NULL);

    Node fixtures("root", "");
    makeRegression(fixtures);
    CvLeaderHeadInfo noOverrides;
    record(noOverrides, ABSENT, ABSENT, ABSENT, ABSENT);
    CvLeaderHeadInfo defaults;
    read(defaults, profile(fixtures, "LEADER_DEFAULTS"));
    record(defaults, 60, 0, 25, -100);
    CvLeaderHeadInfo omitted(defaults);
    read(omitted, profile(fixtures, "LEADER_TEST_OMITTED"));
    CvLeaderHeadInfo empty(defaults);
    read(empty, profile(fixtures, "LEADER_TEST_EMPTY"));
    CvLeaderHeadInfo legacy(defaults);
    read(legacy, profile(fixtures, "LEADER_TEST_LEGACY_ZERO"));
    record(legacy, ABSENT, ABSENT, 25, -100);
    CvLeaderHeadInfo explicitZero(defaults);
    read(explicitZero, profile(fixtures, "LEADER_TEST_EXPLICIT"));
    record(explicitZero, 0, -1, 0, -100);
    CvLeaderHeadInfo duplicates(defaults);
    read(duplicates, profile(fixtures, "LEADER_TEST_DUPLICATE"));
    record(duplicates, 35, 45, 0, -100);
    CvLeaderHeadInfo invalid(defaults);
    read(invalid, profile(fixtures, "LEADER_TEST_INVALID"));
    CHECK(gDLL->diagnostics.size() == 3);
    CHECK(gDLL->diagnostics[0].find("TECH_AGRICULTURE") != std::string::npos);
    CHECK(gDLL->diagnostics[1].find("NOT_A_REAL_ASPECT") != std::string::npos);
    CHECK(gDLL->diagnostics[2].find("TEST_TOO_HIGH") != std::string::npos);
    record(invalid, 50, 30, 25, -100);
    record(defaults, 60, 0, 25, -100);
    record(omitted, 60, 0, 25, -100);
    record(empty, 60, 0, 25, -100);

    int count = GC.getNumWarUtilityAspectAIInfos();
    expect(explicitZero, -1, ABSENT);
    expect(explicitZero, count, ABSENT);
    expect(noOverrides, count, ABSENT);
    explicitZero.setWarUtilityAspectWeight(-1, 0, true);
    explicitZero.setWarUtilityAspectWeight(count, 0, true);
    record(explicitZero, 0, -1, 0, -100);
    contribution(noOverrides, -1, 40, 0); // Existing invalid global-ID policy.
    contribution(explicitZero, count, 40, 0);
    CHECK(gDiagnostics == 9);

    // Non-100 global fallback proves that absence does not hard-code neutral weighting.
    GC.aspects[id(CASH)].percent = 150;
    contribution(noOverrides, id(CASH), 40, 60);
    contribution(legacy, id(CASH), 40, 60);
    contribution(omitted, id(CASH), 40, 24);
    contribution(explicitZero, id(CASH), 40, 0);
    contribution(omitted, id(HIRED), 40, 10);
    contribution(omitted, id(AFFECTION), 40, -40);
    contribution(omitted, id(AFFECTION), -40, 40);
    contribution(explicitZero, id(VASSALS), 100, -1);

    WarUtilityAspect normalFirst(id(HIRED));
    CHECK(run(normalFirst, noOverrides, 40) == 40);
    CHECK(run(normalFirst, explicitZero, 20) == 40);
    CHECK(normalFirst.preCalls == 1 && normalFirst.rivalCalls == 1);
    CHECK(normalFirst.m_kReport.lines.back().find("disabled for this leader") != std::string::npos);
    WarUtilityAspect zeroFirst(id(HIRED));
    CHECK(run(zeroFirst, explicitZero, 20) == 0);
    CHECK(zeroFirst.preCalls == 0 && zeroFirst.rivalCalls == 0);
    CHECK(zeroFirst.m_kReport.lines.size() == 1);
    CHECK(run(zeroFirst, noOverrides, 40) == 40);
    CHECK(zeroFirst.preCalls == 1 && zeroFirst.rivalCalls == 1);
    WarUtilityAspect muted(id(HIRED));
    muted.m_kReport.muted = true;
    CHECK(run(muted, explicitZero, 20) == 0 && muted.m_kReport.lines.empty());
    WarUtilityAspect conventional(id(HIRED));
    CHECK(run(conventional, noOverrides, 40) == 40);
    CHECK(run(conventional, omitted, 20) == 15); // Legacy team aggregation unchanged.

    FDataStreamBase absentStream;
    noOverrides.writeWarUtilityAspectWeights(absentStream);
    CHECK(absentStream.tokens.size() == 1 && absentStream.tokens[0] == "0");
    CvLeaderHeadInfo cached(defaults);
    cached.readWarUtilityAspectWeights(absentStream);
    record(cached, ABSENT, ABSENT, ABSENT, ABSENT);
    FDataStreamBase stream;
    explicitZero.writeWarUtilityAspectWeights(stream);
    // Exercise the production cache payload against reordered IDs.
    std::reverse(GC.aspects.begin(), GC.aspects.end());
    cached.readWarUtilityAspectWeights(stream);
    CHECK(stream.position == stream.tokens.size());
    record(cached, 0, -1, 0, -100);
    FDataStreamBase staleKey;
    staleKey.Write(3);
    staleKey.WriteString("WARUTILITYASPECTAI_REMOVED");
    staleKey.Write(0);
    staleKey.WriteString("TECH_AGRICULTURE");
    staleKey.Write(0);
    staleKey.WriteString(HIRED);
    staleKey.Write(25);
    cached.readWarUtilityAspectWeights(staleKey);
    CHECK(staleKey.position == staleKey.tokens.size());
    record(cached, ABSENT, ABSENT, 25, ABSENT);
    std::printf("PASS: %u offline checks (XML, inheritance, bounds, evaluator, examples, cache payload)\n",
                gChecks);
}
