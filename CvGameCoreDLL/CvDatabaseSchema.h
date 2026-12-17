#pragma once

#ifndef CV_SQLITESCHEMA_H
#define CV_SQLITESCHEMA_H

#define SQL_SCHEMA_VERSION (1)

/*	XANA: 12-16-2026 (Claude) Stored with every game (table Game). Says how
	the XML type keys in the database are to be read. Raise the number by
	hand when a leader or civilization type key is renamed, or reused for
	something else. Printable ASCII, at most 127 characters. Not taken from
	the mod folder's name, which differs between players and need not be ASCII. */
#define SQL_RULESET_KEY "AdvCiv.types.1"

#endif // CV_SQLITESCHEMA_H