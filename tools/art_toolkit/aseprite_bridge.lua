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

if mode == "anatomy_guide" then
  local w = tonumber(app.params["width"]) or 80
  local h = tonumber(app.params["height"]) or 80
  local dirs = math.max(1, math.min(16, tonumber(app.params["directions"]) or 8))
  local fig_h = tonumber(app.params["figure_height"]) or 50
  local feet_y = tonumber(app.params["feet_y"]) or 64
  local head_ratio = tonumber(app.params["head_ratio"]) or 0.21
  local sh_w = tonumber(app.params["shoulder_width"]) or 14
  local hip_w = tonumber(app.params["hip_width"]) or 10
  local pal_csv = app.params["palette"] or ""
  local labels_csv = app.params["tags"] or "S,SE,E,NE,N,NW,W,SW"
  local labels = split_csv(labels_csv)

  local spr = Sprite(w, h, ColorMode.RGB)
  if pal_csv ~= "" then
    local hex_list = split_csv(pal_csv)
    local pal = Palette(#hex_list + 1)
    pal:setColor(0, Color { r = 0, g = 0, b = 0, a = 0 })
    for i, hx in ipairs(hex_list) do
      local clean = hx:gsub("#", "")
      local r = tonumber(clean:sub(1, 2), 16) or 0
      local g = tonumber(clean:sub(3, 4), 16) or 0
      local b = tonumber(clean:sub(5, 6), 16) or 0
      pal:setColor(i, Color { r = r, g = g, b = b, a = 255 })
    end
    spr:setPalette(pal)
  else
    apply_alikhann_palette(spr)
  end

  local guide_layer = spr.layers[1]
  guide_layer.name = "guide_anatomy"
  guide_layer.opacity = 255
  for _, lname in ipairs({"silhouette", "body", "clothing", "head", "detail"}) do
    local nl = spr:newLayer()
    nl.name = lname
  end
  for f = 2, dirs do
    spr:newFrame()
  end

  local cx = math.floor(w / 2)
  local crown_y = math.max(0, feet_y - fig_h)
  local chin_y = math.min(h - 1, crown_y + math.max(2, math.floor(fig_h * head_ratio + 0.5)))
  local sh_y = math.min(h - 1, chin_y + math.max(1, math.floor(fig_h * 0.04 + 0.5)))
  local waist_y = math.min(h - 1, crown_y + math.floor(fig_h * 0.44 + 0.5))
  local hip_y = math.min(h - 1, crown_y + math.floor(fig_h * 0.56 + 0.5))
  local knee_y = math.min(h - 1, crown_y + math.floor(fig_h * 0.78 + 0.5))

  local c_cyan = app.pixelColor.rgba(88, 224, 224, 220)
  local c_gold = app.pixelColor.rgba(242, 198, 92, 230)
  local c_rose = app.pixelColor.rgba(224, 112, 132, 220)
  local c_soft = app.pixelColor.rgba(160, 178, 210, 180)

  local function hline(im, x0, x1, y, col)
    if y < 0 or y >= h then return end
    for x = math.max(0, x0), math.min(w - 1, x1) do
      im:putPixel(x, y, col)
    end
  end

  local guide_img = Image(w, h, ColorMode.RGB)
  for y = crown_y, math.min(h - 1, feet_y) do
    if y % 2 == 0 and cx >= 0 and cx < w then
      guide_img:putPixel(cx, y, c_soft)
    end
  end
  hline(guide_img, cx - math.max(10, sh_w), cx + math.max(10, sh_w), feet_y, c_gold)
  hline(guide_img, cx - 5, cx + 5, crown_y, c_cyan)
  hline(guide_img, cx - 4, cx + 4, chin_y, c_cyan)
  hline(guide_img, cx - math.floor(sh_w / 2), cx + math.floor(sh_w / 2), sh_y, c_rose)
  hline(guide_img, cx - math.max(2, math.floor((sh_w + hip_w) * 0.22)), cx + math.max(2, math.floor((sh_w + hip_w) * 0.22)), waist_y, c_soft)
  hline(guide_img, cx - math.floor(hip_w / 2), cx + math.floor(hip_w / 2), hip_y, c_cyan)
  hline(guide_img, cx - 4, cx + 4, knee_y, c_soft)

  for f = 1, dirs do
    spr:newCel(guide_layer, spr.frames[f], guide_img:clone(), Point(0, 0))
    local tname = labels[f] or ("dir_" .. f)
    local t = spr:newTag(f, f)
    t.name = tname
  end
  if out_path ~= "" then
    spr:saveAs(out_path)
  end
  spr:close()
  return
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
