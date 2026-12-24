# Additional personality XML field inventory

The pinned controls branch adds 49 optional element spellings to the stock leader schema. They represent 24 preferred controls, including seven earlier spellings for the five December 10 UWAI decisions and 18 earlier spellings for the other 19 controls. All 49 describe AI behavior. Their proposed destination is a direct child of `LeaderPersonalityInfo` in `CIV4LeaderPersonalityInfos.xml`. Keep the leader's `Personalities/Personality` references and weights with its identity. The offline tool validates ranges and placement and can transfer the exact written spelling for all 49 elements. Effective-value calculations and flat-to-split equivalence checks cover the five December 10 decisions.

[Controls schema at 0a746c3](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/Assets/XML/Civilizations/CIV4CivilizationsSchema.xml) · [Variant schema at e5d854b](https://github.com/SuperXANA/AdvCiv/blob/e5d854b57395112e3b69caed95349f01b42e8584/Assets/XML/Civilizations/CIV4CivilizationsSchema.xml)

## December 10 decisions

| Preferred field | Accepted earlier spellings | Authoring units | Fallback inputs on the selected personality |
| --- | --- | --- | --- |
| `UWAIPreWarTributeMaxAttitude` | `UWAIDemandWarReparationsAttitudeThreshold` | Attitude, including `NONE` | `DemandTributeAttitudeThreshold` |
| `iUWAINemesisVengefulness` | `UWAIVengefulNemesisAttitudeThreshold`, `iUWAIBaseVengefulNemesisWeight` | 0–12 points | `iRefuseToTalkWarThreshold`, `iBasePeaceWeight` |
| `iUWAIAllyLossConcernPercent` | `UWAIProtectiveAllyAttitudeThreshold`, `iUWAIPeaceDefenderRespect` | 0–200% | `DefensivePactRefuseAttitudeThreshold`, `iWarmongerRespect` |
| `iUWAIAngeredPartnerCostPercent` | `iUWAIDiplomacyTradeValuedPartnerWeight` | 0–200% | `ContactRands/ContactRand` entry for `CONTACT_TRADE_TECH` |
| `iUWAIWarPridePercent` | `iUWAIWarPrideWeight` | 0–100% | `iMakePeaceRand` for each member |

The seven earlier spellings include pairs of operands with separate inheritance. Preserving both operand states carries a parent's dormant draft into a later descendant that sets just one operand. Keep the raw pride spelling to preserve team aggregation. A direct zero percent, even if inherited, contributes a direct share to that team. Valid attitudes throughout this inventory are `NONE` and `ATTITUDE_FURIOUS`, `ATTITUDE_ANNOYED`, `ATTITUDE_CAUTIOUS`, `ATTITUDE_PLEASED`, and `ATTITUDE_FRIENDLY`. Use case-sensitive XML names.

[Reader](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/CvInfo_Civilization.cpp#L1185-L1269) · [Fallback getters](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/CvInfo_Civilization.h#L283-L331) · [Team pride](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/UWAIAgent.cpp#L1220-L1251) · [UWAI authoring reference](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/docs/reviews/uwai-prewar-and-war-utility.md)

## Other controls on the same head

The fallback column describes a profile with no explicit value in its defaults or parent chain. A reference to a stock XML field means the selected personality's effective value. Explicit ranges apply to the override, independent of the range reached by a stock input.

| Preferred field | Earlier spellings in reader priority order | Accepted range and effective fallback |
| --- | --- | --- |
| `iWonderSmallEmpireBuildTurnLimitRand` | `iWonderConstructNewbornEmpireRand` | 0–65535. Small-empire time limit uses `iWonderConstructRand`. |
| `iWonderPeacefulBuildTurnLimitRand` | `iWonderConstructAncientEmpireRand`, `iWonderConstructAnicentEmpireRand` | 0–65535. Second opportunistic build-time limit uses `iWonderConstructRand`. The misspelled alias is accepted. |
| `iWonderHighProductiveCityAttemptRand` | `iWonderConstructAreaCompetitivenessRand` | 0–65535. Productive-city attempt uses `iWonderConstructRand`. |
| `iWonderUnlockTechBonusWeight` | `iWonderResearchRand` | 0–65535. Research-unlock weighting uses `iWonderConstructRand`. |
| `iUWAIWonderOpportunityCostWeight` | `iWonderProductionCovetValue` | 0–65535. Wonder opportunity cost uses `iWonderConstructRand`. |
| `iNonEmergencyDraftBaseProb` | `iDraftUnitProb` | 0–100. Routine draft uses `iBuildUnitProb`. Explicit zero disables the ordinary draft path. |
| `iTechGroundbreakerCheckOneIn` | `iTechTradingPartnerSearchWeight`, `iTechGroundbreakerCheckModulus`, `iTechTradePossibilityMod` | 0–1000. Explicit zero disables this research check. Omission uses `CONTACT_TRADE_TECH` and the legacy strategy-random check. |
| `iUWAIMilitaryLossProductionPercent` | `iUWAIMilitaryOpportunityCostWeight` | 0–200%. Original projected casualty cost is 100%. |
| `iNuclearDeterrenceStrategyWeight` | `iOurWordsAreBackedWithNuclearWeaponsStrategyProb` | 0–43. Alias accepts 0–100 and caps at 43. Omission uses `iBuildUnitProb`. |
| `iPleaGrantChancePercent` | `iAcceptPleaRequestProb` | 0–100%. Draft accepts 0–2147483647 on the original denial curve. Omission uses the effective `CONTACT_GIVE_HELP` divisor on that curve. |
| `iNuclearProductionTacticalWeight` | — | 0–1000. The world nuclear-history term uses `iConquestVictoryWeight` in its multiplier. |
| `iUWAITotalWarBaseConfidencePercent` | `iUWAITotalWarClosebyPersonalConfidence` | 0–1000. Total-war base uses `iMaxWarNearbyPowerRatio`. |
| `iUWAINavalAttackConfidenceCapBasePercent` | `iUWAITotalWarDistantPersonalConfidence` | 0–1000. Naval cap base uses `iMaxWarDistantPowerRatio`. The caller adds 35 to the cap base. |
| `iUWAILimitedWarBaseConfidencePercent` | `iUWAILimitedWarPersonalConfidence` | 0–1000. Limited-war base uses `iLimitedWarPowerRatio`. |
| `iAreaWanderingDefenderPowerRatio` | — | 0–1000. The massing-area defender check uses `iMaxWarNearbyPowerRatio`. |
| `iAtWarAttitudeChange` | — | −100 to 100. Fall back to the game define `AT_WAR_ATTITUDE_CHANGE`. Zero is an override. |
| `iAtPeaceAttitudeChange` | — | −100 to 100. The default flat peace adjustment is 0. |
| `NonStrategicBonusRefuseAttitudeThreshold` | — | Attitude. Fall back to `NONE`, which permits any attitude through this ordinary-resource check. |
| `PiracyRaidMaxTargetAttitude` | `PiracyRaidThemAttitudeThreshold`, `PiracyRaidTargetAttitudeThreshold` | Attitude. Fall back to `DeclareWarThemRefuseAttitudeThreshold`. |

[Scalar and attitude readers](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/CvInfo_Civilization.cpp#L1008-L1139) · [Constructor defaults](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/CvInfo_Civilization.cpp#L439-L526) · [Fallback getters](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/CvInfo_Civilization.h#L206-L282) · [War attitude fallback](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/CvInfo_Civilization.cpp#L676-L682) · [Confidence calculation](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/UWAIAgent.cpp#L2909-L2953)

## Reference order for a future combined schema

The linked field list gives the full sequence of 140 direct children: the 90-entry sequence on the pinned variant branch, these 49 additions, and `Traits` (the optional trait override of a variant, added to the variant schema after the pin, directly after `ParentPersonality`). This table supplies ordering information for offline authoring. The shipped variant schema still accepts its original sequence. [Ordered field list](../../Tools/uwai_compat/order.py)

| Position in `LeaderPersonalityInfo` | Optional addition sequence |
| --- | --- |
| Following `ParentPersonality` | `Traits` (optional trait override; not part of either pinned schema, where `Traits` is a child of `LeaderHeadInfo` only). |
| Following `iWonderConstructRand` | Five wonder rows above, each followed by its own aliases. |
| Following `iBuildUnitProb`, preceding `iBaseAttackOddsChange` | Draft, tech check, military loss, nuclear deterrence, plea, nuclear production, total confidence, naval cap, limited confidence, wandering defender. Each is followed by its aliases. Next come the four canonical UWAI integers in vengefulness, ally loss, angered partner, pride order. Then come their four draft integers in that same decision order. |
| Before `iAtWarAttitudeDivisor` and before `iAtPeaceAttitudeDivisor` | `iAtWarAttitudeChange` and `iAtPeaceAttitudeChange`, respectively. |
| Following `DemandTributeAttitudeThreshold`, preceding `NoGiveHelpAttitudeThreshold` | `UWAIPreWarTributeMaxAttitude`, `UWAIDemandWarReparationsAttitudeThreshold`, `UWAIVengefulNemesisAttitudeThreshold`, `UWAIProtectiveAllyAttitudeThreshold`. |
| Following `HealthBonusRefuseAttitudeThreshold` | `NonStrategicBonusRefuseAttitudeThreshold`. |
| Following `DeclareWarThemRefuseAttitudeThreshold` | `PiracyRaidMaxTargetAttitude`, then its two aliases in the table order. |

The five December 10 decisions keep direct and draft operands literal under `UWAI_PERSONALITY_PERCENT`. Future integration of the five **wonder** columns needs their separate rule. When a wonder column has any override, fill omissions from the effective wonder-rand input before computing that column's median and blending it. When the whole column is omitted, follow the normally blended stock field. The variant implementation counts each loaded eligible personality row once in its stock median, irrespective of selection weight. Adding optional variants can therefore change other personalities' stock-derived results below or above 100% blend. A flat-to-split comparison using the same single-profile roster and exclusions isolates XML migration from that population effect.

[Wonder-specific blend](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/CvGameCoreDLL/UWAI.cpp#L115-L169) · [Variant blend population and median](https://github.com/SuperXANA/AdvCiv/blob/e5d854b57395112e3b69caed95349f01b42e8584/CvGameCoreDLL/UWAI.cpp#L115-L247) · [Drafting and research units](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/docs/reviews/recruitment-research-personality.md) · [Plea legacy units](https://github.com/SuperXANA/AdvCiv/blob/0a746c3112cec63380638aa88995e83aa48ebed8/docs/reviews/aid-and-ordinary-resources.md)
