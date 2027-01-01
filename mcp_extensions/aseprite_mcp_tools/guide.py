from .. import mcp

@mcp.tool()
async def animation_workflow_guide(use_case: str = "character") -> str:
    """Return a concise English guide for animating pixel art well.

    Read it before animating. use_case: "character" (people, creatures,
    attacks, jumps, walks), "idle" (idle and breathing loops, including a
    fighter's ready stance between attacks), "environment" (scenes,
    backgrounds, effects) or anything else for general advice.
    """
    use_case = (use_case or "character").strip().lower()
    header = "Animation Workflow Guide"
    if use_case == "character":
        bullets = [
            "List the key poses before drawing. A jump is crouch -> stretch on takeoff -> airborne -> squash on landing; an attack is windup -> strike -> follow-through. An attack is 4-6 frames, a jump 5-7, a walk 6-8.",
            "Draw each key pose on its own frame. copy_frame from the previous pose, erase_region the parts that move, then redraw them; never draw the new limb over the old one.",
            "On a big move the whole body takes part: weight shifts, torso leans or turns, head follows the torso. On small moves keep at least a 1 px bob or lean. Feet stay on the same ground line unless the character is airborne.",
            "Reuse the pixel boxes from the still: the head stays the same height and width in every frame. Check with render_onion_skin (scale 6), get_bounds (rise and fall frames should mirror) and compare_frames (layer_name/region to isolate a part): 0% means it did not change; a change box covering the whole sprite on a small move means it drifted.",
            "Add anticipation before big moves (lean back before a strike, crouch before a jump).",
            "Squash on impact, stretch on fast motion, and keep the overall volume about the same. Soft bodies (slimes, jelly) deform much more, 30-50% of their size, and change shape on every frame in the air, not only on takeoff and landing.",
            "For very fast moves, use one smear frame instead of in-betweens: the weapon or limb colors stretched along the arc, 1 frame only, 50-80 ms.",
            "Vary timing with set_frame_duration: 80-120 ms for normal frames, 150-250 ms for the anticipation hold, 50-80 ms for the strike.",
            "get_color_stats on each frame must report the same unique_colors count and the same colors. If one drifts, set_palette with your ramps and run quantize_to_palette.",
            "Outlines: one dark color is safest under 32 px. On larger sprites, selective outlining uses a darker outline where the body is in shadow and a lighter one where it is lit, but the outline must always be darker than the fill it borders and than the background.",
            "Idle and walk loops must close: the last frame flows into frame 1. Use set_tag direction pingpong for breathing.",
            "Use tween_cel_positions, offset_cel_positions or oscillate_cel_positions only for rigid objects and secondary motion (bobbing, breathing, hair, capes), never as the main animation.",
            "Tag the range with set_tag, then inspect it with view_sprite (frames=\"1-8\"); an animated GIF cannot be inspected. Use export_animation (scale, background) or export_tag as GIF only for the final deliverable.",
            "Run audit_animation to catch missing cels and layer problems.",
            "Example, a 4-frame sword slash: 1) windup, body leans back with the sword behind the head, 180 ms; 2) strike, sword swept forward as a smear arc, 60 ms; 3) extension, arm and sword fully forward, torso turned, 100 ms; 4) recovery, sword low, weight settling, 120 ms.",
        ]
    elif use_case == "idle":
        bullets = [
            "An idle is a 2-6 frame breathing loop, never a pose held still: a fighter idles before and after every attack, and the attack starts from and returns to the idle pose.",
            "Stance: feet about shoulder width or narrower, knees almost straight. A wide stance with bent knees reads as dancing as soon as it bobs.",
            "Breath: torso, shoulders and head rise and fall 1 px together, on the same frame; the head moves with the shoulders. Only hair, cloth and capes lag one frame behind.",
            "When the hips drop 1 px, the knees soften forward by 1 px. The feet never move.",
            "Arms and a held weapon follow the shoulders by 1 px; the weapon tip may lag a frame, like cloth.",
            "Timing: 150-300 ms per frame. Close the loop: the last frame flows into frame 1 (set_tag direction pingpong suits a 2-3 frame breath).",
            "Check with compare_frames(layer_name=..., region=<feet>) that the feet do not change, and get_bounds that the top of the head moves 1 px at most.",
        ]
    elif use_case == "environment":
        bullets = [
            "Pick the palette first (apply_palette_preset or set_palette) so every layer shares it.",
            "Keep the background lower in contrast and saturation than the foreground, so characters read on top of it.",
            "Build the base scene once and copy it with copy_sprite for variants.",
            "Use propagate_cels for static layers (sky, mountains, ground).",
            "Animate only the moving layers (clouds, birds, water). Tweens and offsets suit these well.",
            "Loops must line up: the last frame should flow into the first. Check with render_onion_skin.",
            "Copy reusable assets across scenes with copy_layers_between_sprites.",
            "Tag loops and export GIFs to check pacing.",
            "Run audit_animation or animation_sanitize to validate layer coverage and overlaps.",
        ]
    elif use_case == "anatomy":
        bullets = [
            "Start with a silhouette study at real gameplay scale (e.g. 50 px tall inside an 80x80 cell) before adding armor or facial pixels.",
            "Vary silhouettes across builds and ancestries: adjust head-to-body ratio, shoulder-to-hip ratio, waist taper, stance width, and spine lean instead of only recoloring one template.",
            "Ground classical landmarks first: crown, chin, shoulder line, ribcage/waist, pelvis/hip, knees, and planted feet baseline (feet_y). Use create_anatomy_template to place guides on a locked reference layer.",
            "Follow gesture and weight: contrapposto, forward combat lean, and asymmetric hand placement read far better than rigid T-poses even in 32-64 px top-down sprites.",
            "Use 3-4 step hue-shifted ramps per skin tone (cool/deep shadows, neutral mid, slightly warm lit highlight) and verify contrast against the actual game floor luminance.",
            "Use convert_reference_to_study with background=\"auto\" on public-domain anatomy/gesture plates (Dürer, Vesalius, Gray, Muybridge) to inspect proportions at pixel scale on a traceable layer.",
            "Run analyze_anatomy_proportions after blocking each pose to check band ratios, binary alpha, L-double staircasing, and top-left light bias (avoid pillow shading).",
        ]
    elif use_case == "eight_dir":
        bullets = [
            "Author 8 directions in consistent order (S, SE, E, NE, N, NW, W, SW) on one shared feet baseline (feet_y).",
            "Maintain volume and height across angles: target <= 3 px height drift and <= 2 px feet drift across idle frames.",
            "Enforce horizontal mirror symmetry on silhouette mass for E/W, SE/SW, and NE/NW while preserving intentional handedness (weapon hand vs shield hand).",
            "Shift depth occlusion cleanly in back views (N, NE, NW): hide front-facing arms/chest details behind the torso instead of letting hands bleed through the back.",
            "Adapt ears, snouts, hair, hoods, and tails per direction so headgear aligns with the skull without floating or clipping eyes.",
            "Run check_direction_coherence (either multi-frame sprite or grid sheet with cell_width/cell_height) to catch height drift, feet slip, mass variance, and asymmetric mirror IoU.",
        ]
    elif use_case == "vfx":
        bullets = [
            "Design every effect as a 3-phase silhouette: anticipation/ignition -> peak impact/smear -> dissipation/lingering motes.",
            "Keep pixel-art VFX strictly binary alpha (0 or 255) with bold pixel clusters so hits stay crisp at 1x gameplay scale.",
            "Use tight 3-5 color hue-shifted ramps (hot bone/white core, saturated mid, darker cool smoke/ember tail) plus a 1 px dark ink outline so bright flashes pop over light floors.",
            "Reserve cyan/teal ramps for mana/arcane effects when the game relies on semantic color coding.",
            "Keep a 2 px transparent safety margin inside each frame cell to avoid edge bleed during sheet export.",
            "Use generate_particle_vfx / generate_projectile_vfx to block editable layered .aseprite sources, then validate with audit_vfx_sheet and export horizontal strips with export_vfx_strip.",
        ]
    elif use_case == "fencing":
        bullets = [
            "Every weapon family needs its own guard, windup, active arc, and recovery rhythm (Monster Hunter principle: never share one swing across longsword, rapier, dane axe, and scythe).",
            "Follow HEMA kinetic chain: lead foot steps and hips twist BEFORE the shoulders and blade whip through; never animate stiff arm-only swings.",
            "Keep 1H and 2H silhouettes distinct: rapier/sabre/dagger/sword keep the off-hand free or on a buckler/guard, while greatsword/spear/halberd/dane axe keep structured two-handed leverage.",
            "Use curved crescent smears for cuts/cleaves (sabre, longsword, axe) and tight straight wind-lines + tip flash for thrusts (rapier, spear).",
            "Use generate_weapon_smear and create_fencing_pose_sheet to block editable 6-phase clips (guard -> anticipation -> strike -> impact -> follow_through -> recovery), then run audit_attack_motion.",
            "Match weapon physics with dedicated impact FX via generate_impact_fx: wall_clang (narrow corridor bounce sparks), boxing_ko (radial KO ring), dagger_crit (point-blank cross-flash), axe_trip (low bearded-axe pull).",
        ]
    elif use_case == "cavalry":
        bullets = [
            "Never paste a standing rider sprite on top of a horse: split mounts into 3 occlusion layers (mount_back, rider_mounted, mount_front) plus optional mounted_weapon.",
            "Anchor every rider strictly by the PELVIS to (saddle_x, saddle_y) and bend the near knee to stirrup_socket scaled to the species real leg length (elf > human > halfling/dwarf).",
            "Follow real biomechanics: 4-beat asymmetric Muybridge gallop with brief suspension on horses, 2-beat diagonal trot, and 2-beat counterbalancing bipedal run on strider_avian mounts.",
            "Use generate_mount_rig_sheet, compose_mounted_rider, audit_mounted_sprite, and generate_stable_prop with strict binary alpha (0/255) and >= 2px transparent margins.",
        ]
    elif use_case == "hair":
        bullets = [
            "Author 8-direction hair strips (448x56 RGBA, MID=(28,28), order S/SE/E/NE/N/NW/W/SW) in pure grayscale (R==G==B, ramp 30/74/104/140/178/220/250) for engine tinting.",
            "Break flat helmet silhouettes with oriented strand grooves (alternating crests and shadow partings), 5+ tone levels, and an anisotropic crown sheen arc lit from top-left.",
            "Keep 3D rotational depth between S, E, and N using a skull/neck occluder; avoid static 2D cutouts and detached 1-2px floating specks.",
            "Use audit_hair_strip to score quality (0-100) and flag weirdness, enhance_hair_strands to upgrade legacy strips non-destructively, and generate_complex_hair for 3D braided/wavy/curled styles.",
        ]
    elif use_case == "blood":
        bullets = [
            "Keep 16+ dark-fantasy blood readable at 1x scale: dark coagulated ink outline (#16060C), deep crimson core, bright arterial highlight, and strict binary alpha (0/255).",
            "Distinguish Bleed (vertical rupture geyser + heavy downward dripping beads) from Poison (viscous green splash + rising swelling/popping acid bubbles).",
            "Provide pure grayscale tintable master strips (R==G==B) so the game engine can modulate blood_color() per species (crimson, goblin green ichor, arcane violet, ash bone).",
            "Author floor decals (blood_pool, blood_splatter_floor, blood_footprints, poison_puddle) in flattened 3/4 top-down ellipses (ry ~ 0.54 * rx) and pool active decals in engine.",
            "Validate every strip with audit_blood_fx for binary alpha, 2px transparent border safety margin, palette budget, and grayscale compliance.",
        ]
    elif use_case == "weather":
        bullets = [
            "Keep all weather sprites, overlays, and lightning bolts strictly binary alpha (0 or 255) for Alikhann's crisp GL Compatibility pixel rendering.",
            "Never use half-alpha mist clouds: author fog wisps and fog bands with Bayer 4x4 ordered dithering.",
            "Author full-screen overlays (rain_sheet, heavy_storm_sheet, snow_sheet, blizzard_sheet, fog_band_sheet) with toroidal spatial wrapping and loop-exact frame displacements.",
            "Reserve cyan/teal ramps strictly for arcane/mana weather (arcane_mote, arcane_tempest); keep regular rain and storm lightning in slate/storm blues.",
            "Use generate_weather_particle_strip, generate_lightning_event (3-phase telegraphed strikes), generate_weather_tile_overlay, and audit_weather_fx before exporting to engine.",
        ]
    elif use_case == "environment_assets":
        bullets = [
            "Use Alikhann's official 6-step ramps and #131019 ink outline with strictly binary alpha (0/255) and ZERO 8-neighbor orphan pixels.",
            "Keep object sprites <= 36 unique colors and 28x28 produce icons <= 16 colors with >= 1px transparent border margin.",
            "Avoid stray cyan outside mana objects: tint mountain snow with blue-biased slate-white ramps (#8FA2C2..#F6F9FD).",
            "For enterable mountains, carve a dark arched/fissured mouth (>= 50% dark pixels) and supply 3 collision boxes (left, right, back) leaving the central corridor clear.",
            "Use generate_tree_sprite, generate_crop_sprite, generate_produce_icon, generate_mountain_structure, generate_landmark_structure, and audit_environment_asset.",
        ]
    elif use_case == "nitpick":
        bullets = [
            "Always run nitpick_refine_loop with an explicit max_colors palette budget (32-36 objects, 16 icons) so selective outlining never bloats unique colors.",
            "Use quantized selective hue-shifted outlining (<= 6 shared dark-tinted buckets) to lift sel_out_ratio from 0.00 to >= 0.55 cleanly.",
            "Remove 8-neighbor silhouette orphans and neutralize stray non-mana cyan unless allow_cyan=True.",
            "Pass cell_width/cell_height on multi-frame or 8-direction sheets so cells never bleed across boundaries.",
            "Rollback guard accepts refinement passes only when craft_score improves or a hard defect (half-alpha, orphan, cyan, color bloat) is fixed.",
        ]
    elif use_case == "pixel_craft":
        bullets = [
            "Replace flat single-color black outlines with selective hue-shifted outlining (sel-out): brighter tinted edge facing the key light, deeper cool edge in shadow.",
            "Break broad flat fills with directional 3-tone form relief (warm hue-shift in highlights, cool hue-shift in shadows) while preserving crisp cluster cohesion.",
            "Preserve intentional 1-2 px eye pupils, rivets, metal clasps, and specular glints when polishing surfaces.",
            "Clean redundant L-double outer corners carefully without disconnecting the silhouette or exposing interior pixels.",
            "Use analyze_pixel_craft_quality to score sprites (0-100) and refine_pixel_craft to output PNG or layered .aseprite (craft_refined, sel_out_edges, highlight_pass).",
        ]
    elif use_case == "lighting":
        bullets = [
            "Keep a clear key-vs-fill color split (e.g. warm torch #ffb458 vs cool moonlight #7ca8ec) so silhouettes stay dramatic in low-key scenes.",
            "Always ground fighters with crisp contact shadows anchored to feet_y before compositing lit actors.",
            "Use directional rim highlights strictly on boundary pixels facing the light source so dark armor separates from dark stone floors.",
            "Use apply_pixel_lighting and compose_battle_diorama with Bayer 4x4 dithering and strict binary alpha (0/255) to keep relit scenes razor-sharp pixel art.",
        ]
    elif use_case == "customization":
        bullets = [
            "Author head customization parts (faces, Kobold frills, hairs, accessories) as 448x56 RGBA strips (8 directions x 56x56 centered at MID=(28,28), order S/SE/E/NE/N/NW/W/SW).",
            "Keep strictly binary alpha (0 or 255) and a 2px transparent safety margin inside every 56x56 cell.",
            "Author tintable parts (hairs, beards, Kobold frills) in pure grayscale (R==G==B, e.g. 30 outline to 250 highlight) so the game engine can tint them across all hair/scale color ramps.",
            "Preserve directional asymmetry intentionally (eye patch, monocle, claw scar, broken horn), and check mirror IoU >= 0.70 on symmetric items via audit_head_strip.",
            "Pack approved strips into editable 8-frame tagged .aseprite files with pack_head_strip_to_aseprite.",
        ]
    elif use_case in ("animatic", "film"):
        bullets = [
            "Keep a strict pixel-perfect canvas (320x180 for Alikhann CineScreen) with zero mixels: integer-lock camera pans and scale all layers/props at 1:1 pixel density.",
            "Frame important subjects inside the letterbox safe zone (default y = 20..160) using rule-of-thirds guides on an opaque camera_guides layer.",
            "Lock ONE palette across the entire shot (<= 40 colors typical) and apply fixed screen-space Bayer 4x4 ordered dithering so colors never boil frame-to-frame.",
            "Block 3D camera moves and two-character weight transfer (lifting, bracing, channeling) in Blender, then run pixelize_render_sequence to produce an editable .aseprite clip + 8-column strip.",
            "Validate cut-to-cut luminance continuity, palette budget, boil rate, and safe-zone contrast with audit_animatic_film before exporting via export_cine_strip.",
        ]
    elif use_case in ("cutscene", "poses", "cutscene_qa"):
        bullets = [
            "Generate expressive 8-direction narrative acting poses (80x80, FEET=(40,64), PITCH=20°) via generate_cutscene_pose_sprite across 5 distinct species (human, dwarf, amurrun, isok, elf).",
            "Validate silhouette readability (compactness, binary alpha, edge margin, 8-dir height consistency, SE<->SW / E<->W / NE<->NW mirror IoU) with audit_pose_silhouette.",
            "Compose native 320x180 CineScreen shots at 1:1 pixel density (zero mixels, integer camera pans) via compose_cutscene_shot, keeping heads above the subtitle band (y < 151).",
            "Score every shot across 8 QA pillars (resolution, palette/alpha, temporal stability, letterbox safe zone, subtitle occlusion, figure-ground contrast, eyeline, rule-of-thirds) via audit_cutscene_qa.",
            "Verify multi-shot cuts for cross-cut luminance jumps and 180-degree rule continuity with audit_cutscene_sequence.",
        ]
    elif use_case in ("dragon", "great_beast", "dragons", "boss"):
        bullets = [
            "Use 160x160 cells (~128px creature body budget, 2px safety margin) matching Alikhann's boss sheet density in top-down 3/4 (PITCH=20°, 8 directions S..SW).",
            "Respect anatomical taxonomy via list_dragon_catalog: Western Dragon (hexapod: 4 legs + 2 wings), Wyvern (tetrapod: 2 legs + 2 wings), Drake (4 legs, 0 wings), Lindworm (2 forelimbs), Amphiptere (0 legs + 2 wings), Eastern Long (5 claws, antlers, pearl), Ryu (3 claws), Yong (4 claws, yeouiju).",
            "Generate layered .aseprite or 8-dir PNG sheets with generate_dragon_sprite across 8 themes, 8 procedural scale/hide patterns (imbricate, ridged_plate, carp_81, feather_scale, stripe_tiger, spotted_leopard, marbled_storm, ember_cracks) and 4 animations (idle, fly, roar, breath).",
            "Audit every great beast with audit_dragon_sprite for binary alpha, palette budget, 128px body extent, edge bleed, orphan pixels, 8-dir mass/mirror coherence, and anatomical limb/claw compliance.",
        ]
    else:
        bullets = [
            "Plan the key poses or states first, then draw each one on its own frame.",
            "Redraw what changes between key frames; move or tween cels only for rigid parts and secondary motion.",
            "Use layer-targeted tools (*_at) to avoid active-cel drift.",
            "Propagate static layers across the frame range.",
            "Vary frame durations: hold important frames longer.",
            "Use tags for loop ranges and export previews early.",
            "Run audit_animation or animation_sanitize to validate layer coverage and overlaps.",
        ]

    lines = [header, f"Use case: {use_case}"]
    lines.extend([f"- {b}" for b in bullets])
    return "\n".join(lines)
