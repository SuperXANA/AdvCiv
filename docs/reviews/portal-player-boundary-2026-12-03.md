# Portal Mist player index boundary

Source `c3f39704d411a7f921a091646147cbc3d5eaf382` is the Claude co-authored independent Portal Mist branch. CyGame's spawn and recalibration methods now reject actor ordinals outside the player table before casting or accessing the map. PortalNetwork applies the same gate at both native entry points before creating or recalibrating a portal. `NO_PLAYER` still requests automatic selection. This changes neither portal policy nor authored XML.

The regression extracts the real four entry points and executes them with engine stand-ins in strict C++03 without exceptions and with UBSan. It checks all allowed player ordinals and the sentinel, out-of-range inputs, coordinates, and force behavior. Restoring either old source file independently fails the regression. It does not test live Python bindings, installed XML, gameplay, or save/reload.

The source-leader example table is deliberately inactive and the default requires a source leader. A compile result cannot show automatic spawning under that configuration. Do not combine this overlay with LeaderPersonalityVariantSystem without designing a typed leader identity lookup.
