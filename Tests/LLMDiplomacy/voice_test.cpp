#include "CvLlmDiploVoice.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <map>
#include <string>
#include <vector>

namespace
{
	char const* const BASE_PROMPT = "Existing diplomacy prompt.";
	char const* const AUTHORED = "Original authored line.";
	enum { DIMENSION_SIZE = 3, WILDCARD = 0, OTHER = 1 << 1, MATCH = 1 << 2 };

	struct Response
	{
		Response(char const* key, int civ, int leader, int attitude, int power)
			: civMask(civ), leaderMask(leader), attitudeMask(attitude), powerMask(power)
		{
			keys.push_back(key);
		}

		bool getCivilizationTypes(int index) const { return has(civMask, index); }
		bool getLeaderHeadTypes(int index) const { return has(leaderMask, index); }
		bool getAttitudeTypes(int index) const { return has(attitudeMask, index); }
		bool getDiplomacyPowerTypes(int index) const { return has(powerMask, index); }
		int getNumDiplomacyText() const { return static_cast<int>(keys.size()); }
		char const* getDiplomacyText(int index) const { return keys.at(index); }

		std::vector<char const*> keys;
		int civMask, leaderMask, attitudeMask, powerMask;

	private:
		static bool has(int mask, int index)
		{
			assert(index >= 0 && index < DIMENSION_SIZE);
			return (mask & (1 << index)) != 0;
		}
	};

	struct Info
	{
		Response& add(char const* key, int civ = WILDCARD, int leader = WILDCARD,
			int attitude = WILDCARD, int power = WILDCARD)
		{
			rows.push_back(Response(key, civ, leader, attitude, power));
			return rows.back();
		}
		int getNumResponses() const { return static_cast<int>(rows.size()); }
		Response const& getResponse(int index) const { return rows.at(index); }

		std::vector<Response> rows;
	};

	struct Localizer
	{
		bool operator()(char const* key, char* out, int capacity) const
		{
			lookups.push_back(key);
			std::map<std::string, std::string>::const_iterator const match = lines.find(key);
			if (match == lines.end() || static_cast<int>(match->second.size()) >= capacity)
				return false;
			std::memcpy(out, match->second.c_str(), match->second.size() + 1);
			return true;
		}

		bool lookedUp(char const* key) const
		{
			for (size_t i = 0; i < lookups.size(); ++i)
				if (lookups[i] == key)
					return true;
			return false;
		}

		std::map<std::string, std::string> lines;
		mutable std::vector<std::string> lookups;
	};

	LlmDiploVoice::Context context()
	{
		LlmDiploVoice::Context result;
		result.iCivilization = result.iLeader = result.iAttitude = result.iPower = 2;
		result.iCivilizations = result.iLeaders = result.iAttitudes = result.iPowers = DIMENSION_SIZE;
		return result;
	}

	bool contains(char const* prompt, char const* text)
	{
		return std::strstr(prompt, text) != NULL;
	}

	void filtersAndVoice()
	{
		Info info;
		Localizer localizer;
		info.add("generic", WILDCARD, WILDCARD, MATCH | OTHER);
		localizer.lines["generic"] = "Generic greeting.";
		info.add("civ", MATCH);
		localizer.lines["civ"] = "Civilization idiom.";
		Response& leader = info.add("leader", WILDCARD, MATCH | OTHER, MATCH);
		localizer.lines["leader"] = "Bonjour, ch\xC3\xA9rie!";
		leader.keys.push_back("leader_second");
		localizer.lines["leader_second"] = "Another turn of phrase.";
		leader.keys.push_back("leader_duplicate");
		localizer.lines["leader_duplicate"] = " \nBonjour,\tch\xC3\xA9rie!  ";
		leader.keys.push_back("leader_authored");
		localizer.lines["leader_authored"] = AUTHORED;
		leader.keys.push_back("blank");
		localizer.lines["blank"] = "";
		leader.keys.push_back("spaces");
		localizer.lines["spaces"] = " \t\r\n";
		leader.keys.push_back("missing");
		info.add("all_four", MATCH, MATCH, MATCH, MATCH);
		localizer.lines["all_four"] = "All four filters match.";
		info.add("wrong_civ", OTHER, MATCH, MATCH, MATCH);
		info.add("wrong_leader", MATCH, OTHER, MATCH, MATCH);
		info.add("wrong_attitude", MATCH, MATCH, OTHER, MATCH);
		info.add("wrong_power", MATCH, MATCH, MATCH, OTHER);
		localizer.lines["wrong_civ"] = "Other civilization.";
		localizer.lines["wrong_leader"] = "Other leader.";
		localizer.lines["wrong_attitude"] = "Other attitude.";
		localizer.lines["wrong_power"] = "Other power.";

		char prompt[4097];
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples examples(prompt, sizeof(prompt), AUTHORED);
		LlmDiploVoice::appendExamples(info, context(), localizer, examples, false);
		assert(examples.count() == 5);
		std::string const result(prompt);
		assert(result.compare(0, std::strlen(BASE_PROMPT), BASE_PROMPT) == 0);
		std::string::size_type const leaderPos = result.find(localizer.lines["leader"]);
		std::string::size_type const secondPos = result.find(localizer.lines["leader_second"]);
		std::string::size_type const allPos = result.find(localizer.lines["all_four"]);
		std::string::size_type const civPos = result.find(localizer.lines["civ"]);
		std::string::size_type const genericPos = result.find(localizer.lines["generic"]);
		assert(leaderPos < secondPos && secondPos < civPos && allPos < civPos && civPos < genericPos
			&& genericPos != std::string::npos);
		assert(result.find(localizer.lines["leader"], leaderPos + 1) == std::string::npos);
		assert(!contains(prompt, AUTHORED) && !contains(prompt, "missing"));
		assert(!localizer.lookedUp("wrong_civ") && !localizer.lookedUp("wrong_leader")
			&& !localizer.lookedUp("wrong_attitude") && !localizer.lookedUp("wrong_power"));

		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples specific(prompt, sizeof(prompt), AUTHORED);
		LlmDiploVoice::appendExamples(info, context(), localizer, specific, true);
		assert(specific.count() == 4 && !contains(prompt, localizer.lines["generic"].c_str()));
		std::puts("PASS voice examples match all active dimensions, prefer named voices, and preserve localized UTF-8");
	}

	void greetingFallback()
	{
		Info followup;
		followup.add("generic_followup");
		followup.add("empty_specific", WILDCARD, MATCH);
		Info greeting;
		greeting.add("generic_greeting");
		greeting.add("diamond_friendly", WILDCARD, MATCH, MATCH);
		greeting.add("lily_friendly", WILDCARD, OTHER, MATCH);
		greeting.add("lily_furious", WILDCARD, OTHER, OTHER);
		Localizer localizer;
		localizer.lines["generic_followup"] = "What else did you have in mind?";
		localizer.lines["empty_specific"] = "";
		localizer.lines["generic_greeting"] = "Welcome.";
		// From the Diamond Tiara and Lily Valley leader text XML at MLPCiv 88b5f58.
		localizer.lines["diamond_friendly"] = "Hello, [CT_NAME]! What business do you have with us today?";
		localizer.lines["lily_friendly"] = "Hiya, [CT_NAME]! How you doing today? Anything I can do to help out?";
		localizer.lines["lily_furious"] = "[CT_NAME], I'm kinda busy right now. What is it?";
		char prompt[4097];
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples diamond(prompt, sizeof(prompt), AUTHORED);
		LlmDiploVoice::appendVoiceExamples(followup, &greeting, context(), localizer, diamond);
		assert(diamond.count() == 1 && contains(prompt, localizer.lines["diamond_friendly"].c_str()));
		assert(!contains(prompt, localizer.lines["generic_followup"].c_str()));
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples diamondAuthored(prompt, sizeof(prompt), localizer.lines["diamond_friendly"].c_str());
		LlmDiploVoice::appendVoiceExamples(greeting, static_cast<Info const*>(NULL), context(), localizer, diamondAuthored);
		assert(diamondAuthored.count() == 0 && std::strcmp(prompt, BASE_PROMPT) == 0);

		LlmDiploVoice::Context lilyContext = context();
		lilyContext.iLeader = 1;
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples lily(prompt, sizeof(prompt), AUTHORED);
		LlmDiploVoice::appendVoiceExamples(followup, &greeting, lilyContext, localizer, lily);
		assert(lily.count() == 1 && contains(prompt, localizer.lines["lily_friendly"].c_str()));
		lilyContext.iAttitude = 1;
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples lilyFurious(prompt, sizeof(prompt), AUTHORED);
		LlmDiploVoice::appendVoiceExamples(followup, &greeting, lilyContext, localizer, lilyFurious);
		assert(lilyFurious.count() == 1 && contains(prompt, localizer.lines["lily_furious"].c_str()));

		followup.add("specific_followup", WILDCARD, MATCH);
		localizer.lines["specific_followup"] = "Let us get back to business.";
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples specific(prompt, sizeof(prompt), AUTHORED);
		LlmDiploVoice::appendVoiceExamples(followup, &greeting, context(), localizer, specific);
		assert(specific.count() == 1 && contains(prompt, localizer.lines["specific_followup"].c_str()));

		LlmDiploVoice::Context unvoiced = context();
		unvoiced.iLeader = 0;
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples generic(prompt, sizeof(prompt), AUTHORED);
		LlmDiploVoice::appendVoiceExamples(followup, &greeting, unvoiced, localizer, generic);
		assert(generic.count() == 1 && contains(prompt, localizer.lines["generic_followup"].c_str()));
		std::puts("PASS eligible followups use the current voice, matching greeting voice, or current generic text in that order");
	}

	void budgets()
	{
		Info info;
		Localizer localizer;
		info.add("oversize");
		localizer.lines["oversize"] = std::string(513, 'o');
		info.add("boundary");
		localizer.lines["boundary"] = std::string(510, 'b') + "\xC3\xA9";
		char const* const otherKeys[] = { "one", "two", "three", "four", "five", "six", "seven" };
		for (size_t i = 0; i < sizeof(otherKeys) / sizeof(otherKeys[0]); ++i)
		{
			info.add(otherKeys[i]);
			localizer.lines[otherKeys[i]] = std::string("Sample number ") + otherKeys[i] + ".";
		}

		char prompt[4097];
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples full(prompt, sizeof(prompt), AUTHORED);
		LlmDiploVoice::appendExamples(info, context(), localizer, full, false);
		assert(full.count() == 6);
		assert(contains(prompt, localizer.lines["boundary"].c_str()));
		assert(!contains(prompt, localizer.lines["oversize"].c_str()));
		assert(contains(prompt, localizer.lines["five"].c_str()));
		assert(!contains(prompt, localizer.lines["six"].c_str()));

		Info tinyInfo;
		tinyInfo.add("one");
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples single(prompt, sizeof(prompt), AUTHORED);
		LlmDiploVoice::appendExamples(tinyInfo, context(), localizer, single, false);
		assert(single.count() == 1);
		std::string const expected(prompt);
		int const exact = static_cast<int>(expected.size()) + 1;
		prompt[exact] = '!';
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples exactFit(prompt, exact, AUTHORED);
		LlmDiploVoice::appendExamples(tinyInfo, context(), localizer, exactFit, false);
		assert(exactFit.count() == 1 && expected == prompt && prompt[exact] == '!');
		prompt[exact - 1] = '!';
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples tooSmall(prompt, exact - 1, AUTHORED);
		LlmDiploVoice::appendExamples(tinyInfo, context(), localizer, tooSmall, false);
		assert(tooSmall.count() == 0 && std::strcmp(prompt, BASE_PROMPT) == 0 && prompt[exact - 1] == '!');

		Info noUsable;
		noUsable.add("unknown");
		noUsable.add("blank");
		localizer.lines["blank"] = "";
		std::strcpy(prompt, BASE_PROMPT);
		LlmDiploVoice::Examples empty(prompt, sizeof(prompt), AUTHORED);
		LlmDiploVoice::appendExamples(noUsable, context(), localizer, empty, false);
		assert(empty.count() == 0 && std::strcmp(prompt, BASE_PROMPT) == 0);
		std::puts("PASS voice examples enforce count, byte and total budgets without leaving a dangling header");
	}
}

int main()
{
	filtersAndVoice();
	greetingFallback();
	budgets();
}
