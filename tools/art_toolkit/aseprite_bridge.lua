-- Alikhann Art Toolkit - Headless Aseprite Lua Bridge
-- Usage:
--   Aseprite.exe -b file.aseprite --script tools/art_toolkit/aseprite_bridge.lua --script-param mode=inspect --script-param out=out.json
--   Aseprite.exe -b file.aseprite --script tools/art_toolkit/aseprite_bridge.lua --script-param mode=export --script-param out=out.png
--   Aseprite.exe -b --script-param mode=new_template --script-param width=64 --script-param height=64 --script-param frames=1 --script-param layers=shadow,base,detail --script-param out=out.aseprite --script tools/art_toolkit/aseprite_bridge.lua

local mode = app.params["mode"] or "inspect"
local out_path = app.params["out"] or ""

local function json_str(s)
  s = tostring(s or "")
  s = s:gsub("\\", "\\\\"):gsub('"', '\\"'):gsub("\n", "\\n")
  return '"' .. s .. '"'
end

local function split_csv(s)
  local out = {}
  if not s or s == "" then return out end
  for part in string.gmatch(s, "([^,]+)") do
    table.insert(out, part)
  end
  return out
end

local function apply_alikhann_palette(spr)
  -- Dark-fantasy base palette (transparent, ink #161016, steel, bronze, leather, linen, skin, mana cyan)
  local hex = {
    {0, 0, 0, 0},
    {22, 16, 22, 255},     -- ink contour
    {52, 58, 72, 255},     -- dark steel shadow
    {92, 102, 118, 255},   -- dark steel mid
    {152, 164, 178, 255},  -- dark steel light
    {216, 224, 232, 255},  -- steel glint
    {84, 54, 34, 255},     -- aged bronze shadow
    {146, 98, 52, 255},    -- aged bronze mid
    {204, 152, 78, 255},   -- aged bronze light
    {56, 40, 32, 255},     -- leather shadow
    {96, 68, 48, 255},     -- leather mid
    {138, 102, 74, 255},   -- leather light
    {54, 52, 48, 255},     -- linen dark
    {92, 86, 78, 255},     -- linen mid
    {142, 134, 118, 255},  -- linen light
    {164, 103, 63, 255},   -- skin shadow
    {215, 154, 98, 255},   -- skin mid
    {236, 194, 146, 255},  -- skin light
    {48, 132, 142, 255},   -- mana cyan dark (mana only!)
    {111, 216, 208, 255},  -- mana cyan light (mana only!)
    {134, 38, 44, 255},    -- blood crimson
    {74, 106, 68, 255},    -- sage cloth
  }
  local pal = Palette(#hex)
  for i, c in ipairs(hex) do
    pal:setColor(i - 1, Color { r = c[1], g = c[2], b = c[3], a = c[4] })
  end
  spr:setPalette(pal)
end

if mode == "new_template" then
  local w = tonumber(app.params["width"]) or 64
  local h = tonumber(app.params["height"]) or 64
  local n_frames = math.max(1, tonumber(app.params["frames"]) or 1)
  local layer_names = split_csv(app.params["layers"] or "base,detail")
  if #layer_names == 0 then layer_names = { "base" } end
  local tag_name = app.params["tag"] or ""

  local spr = Sprite(w, h, ColorMode.RGB)
  apply_alikhann_palette(spr)
  spr.layers[1].name = layer_names[1]
  for i = 2, #layer_names do
    local nl = spr:newLayer()
    nl.name = layer_names[i]
  end
  for f = 2, n_frames do
    spr:newFrame()
  end
  if tag_name ~= "" and n_frames >= 1 then
    local t = spr:newTag(1, n_frames)
    t.name = tag_name
  end
  if out_path ~= "" then
    spr:saveAs(out_path)
  end
  spr:close()
  return
end

local spr = app.activeSprite
if not spr then
  print("ERROR: no active sprite")
  return
end

if mode == "inspect" then
  local layers = {}
  for _, l in ipairs(spr.layers) do
    table.insert(layers, string.format('{"name":%s,"visible":%s,"opacity":%d}', json_str(l.name), tostring(l.isVisible), l.opacity or 255))
  end
  local tags = {}
  for _, t in ipairs(spr.tags) do
    table.insert(tags, string.format('{"name":%s,"from":%d,"to":%d}', json_str(t.name), t.fromFrame.frameNumber, t.toFrame.frameNumber))
  end
  local pal_size = spr.palettes[1] and #spr.palettes[1] or 0
  local payload = string.format(
    '{"file":%s,"width":%d,"height":%d,"frames":%d,"palette_size":%d,"layers":[%s],"tags":[%s]}\n',
    json_str(spr.filename), spr.width, spr.height, #spr.frames, pal_size,
    table.concat(layers, ","), table.concat(tags, ",")
  )
  if out_path ~= "" then
    local f = io.open(out_path, "w")
    if f then f:write(payload); f:close() end
  else
    print(payload)
  end
elseif mode == "export" and out_path ~= "" then
  app.command.ExportSpriteSheet {
    ui = false,
    type = SpriteSheetType.HORIZONTAL,
    textureFilename = out_path,
    dataFilename = out_path .. ".json",
    dataFormat = SpriteSheetDataFormat.JSON_ARRAY,
    listLayers = true,
    listTags = true,
  }
end
