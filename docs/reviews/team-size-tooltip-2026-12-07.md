# Team-size attitude tooltip

`LeaderTeamSizeBuild-ChatGPT` was reviewed at
[3bbbcc80](https://github.com/SuperXANA/AdvCiv/commit/3bbbcc80b9b6f97027d41887afb796aeb9b6b3eb)
against the [user's team-size source](https://github.com/SuperXANA/AdvCiv/commit/9d0004e21a9e9f4df0abc89a4d7fb2e7dad98a58)
and [AdvCiv 1.14](https://github.com/SuperXANA/AdvCiv/commit/5970334b64a875b5cdb370c94fc9a98db4eacda6).
The November review verified that the AI and the hidden-attitude breakdown
share the team-size formula. This pass checks the label and concealment
behavior where that formula enters the breakdown.

- With a `-2` tolerance modifier, a two-member team gives a one-member
  opponent a `-1` penalty and another two-member team a `-2` penalty. Both
  previously displayed “Your team is too big.” Those penalties now use
  the neutral team-size attitude text in English, French, German, Italian,
  and Spanish. Larger teams continue to use the existing line.
  [Formula](https://github.com/SuperXANA/AdvCiv/blob/3bbbcc80b9b6f97027d41887afb796aeb9b6b3eb/CvGameCoreDLL/CvPlayerAI.cpp#L8577-L8585) ·
  [Original tooltip call](https://github.com/SuperXANA/AdvCiv/blob/3bbbcc80b9b6f97027d41887afb796aeb9b6b3eb/CvGameCoreDLL/CvGameTextMgr.cpp#L16250-L16265)
- The tooltip passed the personality-dependent term through even when
  Random Personalities hid the first-impression and rank terms. The tooltip
  now uses the baseline size difference when the personality is hidden and
  uses the full term otherwise, including in game debug mode. The AI still
  computes the full attitude. The standard configuration enables hidden
  attitude lines, and the standard leader XML omits the optional modifier.
  [Concealment rule](https://github.com/SuperXANA/AdvCiv/blob/3bbbcc80b9b6f97027d41887afb796aeb9b6b3eb/CvGameCoreDLL/CvGameTextMgr.cpp#L16179-L16189) ·
  [Default configuration](https://github.com/SuperXANA/AdvCiv/blob/3bbbcc80b9b6f97027d41887afb796aeb9b6b3eb/Assets/XML/GlobalDefines_advc.xml#L877-L883)

`python3 tests/team-size-tooltip/check.py` exercised 18,144 combinations of
team sizes, modifiers and visibility options. It compiled the actual
function body and tooltip call under strict C++03 with exceptions disabled
and UBSan, using stand-ins for the engine and text renderer. The old source
fails the displayed-text assertion. The fixture also parses both XML keys
and checks each language's numeric argument. In-game display is unverified.

Extreme signed XML values still require separate arithmetic work. Negating
`INT_MIN` is undefined. Even a representable term of `-2147483647` combined
with a first-impression sum of `-2` would overflow before the game clamps the
cached result. The tooltip and war modifier also add to signed partial
totals. This tooltip correction keeps the existing arithmetic and leaves the
extreme input range open.
[Attitude sum](https://github.com/SuperXANA/AdvCiv/blob/3bbbcc80b9b6f97027d41887afb796aeb9b6b3eb/CvGameCoreDLL/CvPlayerAI.cpp#L7688-L7724) ·
[War modifier](https://github.com/SuperXANA/AdvCiv/blob/3bbbcc80b9b6f97027d41887afb796aeb9b6b3eb/CvGameCoreDLL/CvPlayerAI.cpp#L7995-L8000)
