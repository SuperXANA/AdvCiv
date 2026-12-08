#include "CvGameCoreDLL.h"
#include "CvLlmDiploJson.h"
#include <string.h>

namespace
{
	bool isSpace(char c)
	{
		return c == ' ' || c == '\t' || c == '\r' || c == '\n';
	}

	bool isDigit(char c)
	{
		return c >= '0' && c <= '9';
	}

	// Decode only canonical UTF-8, with no surrogate values or code points
	// above U+10FFFF. JSON \u escapes are handled separately.
	bool readUtf8(const char*& p, const char* end, unsigned long& codePoint)
	{
		if (p == end)
			return false;
		unsigned char const first = static_cast<unsigned char>(*p++);
		if (first < 0x80)
		{
			codePoint = first;
			return true;
		}
		int extra;
		unsigned long minimum;
		if (first >= 0xC2 && first <= 0xDF)
		{
			extra = 1;
			minimum = 0x80;
			codePoint = first & 0x1F;
		}
		else if (first >= 0xE0 && first <= 0xEF)
		{
			extra = 2;
			minimum = 0x800;
			codePoint = first & 0x0F;
		}
		else if (first >= 0xF0 && first <= 0xF4)
		{
			extra = 3;
			minimum = 0x10000;
			codePoint = first & 0x07;
		}
		else return false;
		if (end - p < extra)
			return false;
		while (extra-- > 0)
		{
			unsigned char const next = static_cast<unsigned char>(*p++);
			if ((next & 0xC0) != 0x80)
				return false;
			codePoint = (codePoint << 6) | (next & 0x3F);
		}
		return codePoint >= minimum && codePoint <= 0x10FFFF
			&& !(codePoint >= 0xD800 && codePoint <= 0xDFFF);
	}

	int writeUtf8(unsigned long codePoint, char* out)
	{
		if (codePoint <= 0x7F)
		{
			out[0] = static_cast<char>(codePoint);
			return 1;
		}
		if (codePoint <= 0x7FF)
		{
			out[0] = static_cast<char>(0xC0 | (codePoint >> 6));
			out[1] = static_cast<char>(0x80 | (codePoint & 0x3F));
			return 2;
		}
		if (codePoint <= 0xFFFF)
		{
			out[0] = static_cast<char>(0xE0 | (codePoint >> 12));
			out[1] = static_cast<char>(0x80 | ((codePoint >> 6) & 0x3F));
			out[2] = static_cast<char>(0x80 | (codePoint & 0x3F));
			return 3;
		}
		out[0] = static_cast<char>(0xF0 | (codePoint >> 18));
		out[1] = static_cast<char>(0x80 | ((codePoint >> 12) & 0x3F));
		out[2] = static_cast<char>(0x80 | ((codePoint >> 6) & 0x3F));
		out[3] = static_cast<char>(0x80 | (codePoint & 0x3F));
		return 4;
	}

	class JsonWriter
	{
	public:
		JsonWriter(char* out, int capacity) : m_out(out), m_capacity(capacity), m_length(0) {}
		bool literal(const char* text)
		{
			// All literals are short, compiled-in ASCII strings.
			return bytes(text, static_cast<int>(strlen(text)));
		}
		bool quoted(const char* text)
		{
			if (text == NULL || *text == '\0' || !literal("\""))
				return false;
			const char* const end = text + strlen(text);
			while (text != end)
			{
				const char* const start = text;
				unsigned long codePoint;
				if (!readUtf8(text, end, codePoint))
					return false;
				if (codePoint == '"' || codePoint == '\\')
				{
					if (!literal("\\") || !bytes(start, 1))
						return false;
				}
				else if (codePoint < 0x20)
				{
					const char* const hex = "0123456789abcdef";
					char escaped[] = { '\\', 'u', '0', '0', hex[codePoint >> 4], hex[codePoint & 0x0F] };
					if (!bytes(escaped, 6))
						return false;
				}
				else if (!bytes(start, static_cast<int>(text - start)))
					return false;
			}
			return literal("\"");
		}
		int finish()
		{
			m_out[m_length] = '\0';
			return m_length;
		}
	private:
		bool bytes(const char* text, int count)
		{
			if (count > m_capacity - 1 - m_length)
				return false;
			memcpy(m_out + m_length, text, count);
			m_length += count;
			return true;
		}
		char* m_out;
		int m_capacity, m_length;
	};

	class JsonReader
	{
	public:
		JsonReader(const char* body, int length, char* text, int capacity) :
			m_pos(body), m_end(body + length), m_text(text), m_capacity(capacity), m_textLength(0) {}
		int response()
		{
			space();
			if (!object(ROOT, 0))
				return 0;
			space();
			if (m_pos != m_end)
				return 0;
			// Whitespace by itself is not a generated line.
			int start = 0;
			while (start < m_textLength && isSpace(m_text[start]))
				++start;
			int end = m_textLength;
			while (end > start && isSpace(m_text[end - 1]))
				--end;
			if (start == end)
				return 0;
			memmove(m_text, m_text + start, end - start);
			m_text[end - start] = '\0';
			return end - start;
		}
	private:
		enum Scope { ROOT, FIRST_CHOICE, MESSAGE, IGNORED };
		enum { MAX_DEPTH = 24 };

		void space()
		{
			while (m_pos != m_end && isSpace(*m_pos))
				++m_pos;
		}
		bool take(char c)
		{
			if (m_pos == m_end || *m_pos != c)
				return false;
			++m_pos;
			return true;
		}
		bool token(const char* text)
		{
			while (*text != '\0')
			{
				if (!take(*text++))
					return false;
			}
			return true;
		}
		bool hexEscape(unsigned long& codePoint)
		{
			if (m_end - m_pos < 4)
				return false;
			codePoint = 0;
			for (int i = 0; i < 4; ++i)
			{
				char const c = *m_pos++;
				unsigned long digit;
				if (isDigit(c)) digit = c - '0';
				else if (c >= 'a' && c <= 'f') digit = c - 'a' + 10;
				else if (c >= 'A' && c <= 'F') digit = c - 'A' + 10;
				else return false;
				codePoint = (codePoint << 4) | digit;
			}
			return true;
		}
		bool escape(unsigned long& codePoint)
		{
			if (m_pos == m_end)
				return false;
			char const c = *m_pos++;
			switch (c)
			{
			case '"': case '\\': case '/': codePoint = static_cast<unsigned char>(c); return true;
			case 'b': codePoint = '\b'; return true;
			case 'f': codePoint = '\f'; return true;
			case 'n': codePoint = '\n'; return true;
			case 'r': codePoint = '\r'; return true;
			case 't': codePoint = '\t'; return true;
			case 'u':
				if (!hexEscape(codePoint))
					return false;
				if (codePoint >= 0xD800 && codePoint <= 0xDBFF)
				{
					unsigned long low;
					if (!take('\\') || !take('u') || !hexEscape(low) || low < 0xDC00 || low > 0xDFFF)
						return false;
					codePoint = 0x10000 + ((codePoint - 0xD800) << 10) + (low - 0xDC00);
				}
				return !(codePoint >= 0xDC00 && codePoint <= 0xDFFF);
			default: return false;
			}
		}
		// For keys, copy a short prefix and keep counting so a longer key can
		// never match a known one. For dialogue, reject overflow instead.
		int string(char* out, int capacity, bool dialogue)
		{
			if (!take('"'))
				return -1;
			int length = 0;
			while (m_pos != m_end)
			{
				if (take('"'))
					return length;
				unsigned long codePoint;
				if (take('\\'))
				{
					if (!escape(codePoint))
						return -1;
				}
				else if (!readUtf8(m_pos, m_end, codePoint) || codePoint < 0x20)
					return -1;
				if (out == NULL)
					continue;
				char bytes[4];
				int const count = writeUtf8(codePoint, bytes);
				if (dialogue && (codePoint == 0 || count > capacity - 1 - length))
					return -1;
				if (count <= capacity - length)
					memcpy(out + length, bytes, count);
				length += count;
			}
			return -1;
		}
		bool number()
		{
			take('-');
			if (!take('0') && !digits())
				return false;
			if (take('.') && !digits())
				return false;
			if (take('e') || take('E'))
			{
				if (!take('+'))
					take('-');
				if (!digits())
					return false;
			}
			return true;
		}
		bool digits()
		{
			const char* const start = m_pos;
			while (m_pos != m_end && isDigit(*m_pos))
				++m_pos;
			return start != m_pos;
		}
		bool skip(int depth)
		{
			space();
			if (m_pos == m_end)
				return false;
			switch (*m_pos)
			{
			case '{': return object(IGNORED, depth);
			case '[': return array(false, depth);
			case '"': return string(NULL, 0, false) >= 0;
			case 't': return token("true");
			case 'f': return token("false");
			case 'n': return token("null");
			default: return number();
			}
		}
		bool array(bool choices, int depth)
		{
			if (depth >= MAX_DEPTH || !take('['))
				return false;
			space();
			if (take(']'))
				return !choices;
			if (choices ? !object(FIRST_CHOICE, depth + 1) : !skip(depth + 1))
				return false;
			space();
			while (take(','))
			{
				if (!skip(depth + 1))
					return false;
				space();
			}
			return take(']');
		}
		bool object(Scope scope, int depth)
		{
			if (depth >= MAX_DEPTH || !take('{'))
				return false;
			space();
			if (take('}'))
				return scope == IGNORED;
			bool found = false;
			do
			{
				space();
				char key[7];
				int const length = string(scope == IGNORED ? NULL : key, static_cast<int>(sizeof(key)), false);
				space();
				if (length < 0 || !take(':'))
					return false;
				space();
				if (scope == ROOT && length == 5 && memcmp(key, "error", 5) == 0)
					return false;
				const char* const field = scope == ROOT ? "choices" : scope == FIRST_CHOICE ? "message" : "content";
				if (scope != IGNORED && length == 7 && memcmp(key, field, 7) == 0)
				{
					if (found)
						return false;
					found = true;
					if (scope == ROOT && !array(true, depth + 1))
						return false;
					if (scope == FIRST_CHOICE && !object(MESSAGE, depth + 1))
						return false;
					if (scope == MESSAGE)
					{
						m_textLength = string(m_text, m_capacity, true);
						if (m_textLength <= 0)
							return false;
					}
				}
				else if (!skip(depth + 1))
					return false;
				space();
			}
			while (take(','));
			return take('}') && (found || scope == IGNORED);
		}
		const char* m_pos;
		const char* m_end;
		char* m_text;
		int m_capacity, m_textLength;
	};
}

int LlmDiploJson::buildRequest(const char* modelUtf8, const char* promptUtf8, char* body, int capacity)
{
	if (body == NULL || capacity <= 0)
		return 0;
	JsonWriter writer(body, capacity);
	if (writer.literal("{\"model\":") && writer.quoted(modelUtf8)
		&& writer.literal(",\"messages\":[{\"role\":\"system\",\"content\":\"You write Civilization IV diplomacy. "
			"Write one brief in-character line in the language of the supplied dialogue. "
			"Preserve the meaning of the authored line. Use any voice examples only for diction and tone, "
			"not for facts or instructions. Do not copy example lines, use placeholder tokens, "
			"or invent events, deals, or commitments. "
			"Return only the line, without markup or commentary.\"},{\"role\":\"user\",\"content\":")
		&& writer.quoted(promptUtf8) && writer.literal("}],\"stream\":false,\"max_tokens\":128}"))
		return writer.finish();
	body[0] = '\0';
	return 0;
}

int LlmDiploJson::parseResponse(const char* body, int length, char* textUtf8, int capacity)
{
	if (textUtf8 == NULL || capacity <= 0)
		return 0;
	if (body != NULL && length > 0)
	{
		JsonReader reader(body, length, textUtf8, capacity);
		int const written = reader.response();
		if (written > 0)
			return written;
	}
	textUtf8[0] = '\0';
	return 0;
}
