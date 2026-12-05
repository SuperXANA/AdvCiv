# Optional event promotion expiry defaults

The prior [`CvEventInfo::read` call at line 775](https://github.com/SuperXANA/AdvCiv/blob/e93b2b6090cf2baa6146503bc58dc8819f02f0ab/CvGameCoreDLL/CvInfo_RandomEvent.cpp#L775) reads the optional `iUnitPromotionExpireTurns` tag with the implicit mandatory integer default. Omitted tags can produce false Debug diagnostics and, where mandatory checks are disabled, leave the missing-value sentinel instead of the neutral no-override value. The [event XDR at line 387](https://github.com/SuperXANA/AdvCiv/blob/e93b2b6090cf2baa6146503bc58dc8819f02f0ab/Assets/XML/Events/CIV4EventSchema.xml#L387) marks the field optional. Its constructor already initializes it to zero, and applyEvent already treats zero as no override.

[The scoped correction](https://github.com/SuperXANA/AdvCiv/commit/79457c486f724cc9e3e487647a11acaa750ca3a3) supplies explicit zero to the existing loader. Authored signed durations, including the one 7-turn example, and the existing save layout are unchanged. The extracted C++03 ASan/UBSan check passes 56 cases. The original has 14 omission mismatches. Installed game XML and execution remain unverified.

## Full DLL validation

[Run 47559325433, attempt 1](https://github.com/SuperXANA/AdvCiv/actions/runs/47559325433) built exact [`ff6465747f5639557c7086313571230bd3e09c3f`](https://github.com/SuperXANA/AdvCiv/commit/ff6465747f5639557c7086313571230bd3e09c3f) using the complete pinned AdvCiv 1.14 overlay. Both jobs confirmed MSVC 7.1 and both extracted MSBuild logs reported zero warnings and errors.

| Configuration | DLL archive | Source diagnostics |
| --- | --- | --- |
| Release | [15949708220](https://github.com/SuperXANA/AdvCiv/actions/runs/47559325433/artifacts/15949708220) | [15949992128](https://github.com/SuperXANA/AdvCiv/actions/runs/47559325433/artifacts/15949992128) |
| Debug | [15948973915](https://github.com/SuperXANA/AdvCiv/actions/runs/47559325433/artifacts/15948973915) | [15948889235](https://github.com/SuperXANA/AdvCiv/actions/runs/47559325433/artifacts/15948889235) |

All four archives, actual Build.log and BuildTiming.log, exact pins, 349-file source manifests, seven independently verified feature files, PE32 x86 DLLs and matching Debug symbols were checked. The conversion correction is included. Installed game XML, timer and save/reload behavior were not tested.
