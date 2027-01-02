#pragma once

// Synchronous simulation callbacks only. Carry a known cause through the
// nested deal machinery without changing deal semantics or savegame state.
// A nested operation restores its caller's context on every exit.
class CvAgreementScope
{
public:
	enum Cause { ORDINARY, COPY, VOTE, VASSALAGE, WAR_CASCADE };
	explicit CvAgreementScope(Cause eCause) : m_ePrevious(m_eCurrent)
	{
		m_eCurrent = eCause;
	}
	~CvAgreementScope() { m_eCurrent = m_ePrevious; }

	static Cause current() { return m_eCurrent; }
	static const char* endKey()
	{
		switch (current())
		{
		case VOTE: return "VOTE";
		case VASSALAGE: return "VASSALAGE";
		case WAR_CASCADE: return "WAR_CASCADE";
		default: return "UNKNOWN";
		}
	}

private:
	CvAgreementScope(CvAgreementScope const&);
	CvAgreementScope& operator=(CvAgreementScope const&);
	static Cause m_eCurrent;
	Cause m_ePrevious;
};
