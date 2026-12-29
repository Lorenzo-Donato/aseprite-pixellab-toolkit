local root=app.params.root.."/"
local s=app.open(root.."art_src/aseprite/cat_folk.aseprite")
assert(s.width==448 and s.height==56 and #s.frames==4 and #s.layers==2)
local out=root.."assets/characters/head/amurrun"
for i=1,4 do
 for _,layer in ipairs(s.layers) do
  local im=Image(s.spec)
  local cel=layer:cel(i)
  im:drawImage(cel.image,cel.position)
  local counts={}
  for px in im:pixels() do
   local a=app.pixelColor.rgbaA(px())
   assert(a==0 or a==255)
   if a==255 then counts[px.x//56]=true end
  end
  for d=0,7 do assert(counts[d]) end
  if layer.name=="Faces" then
   im:saveAs(out.."_face"..(i-1)..".png")
   im:saveAs(out.."_f_face"..(i-1)..".png")
  else
   assert(layer.name=="Orelhas")
   im:saveAs(out.."_orelha"..(i-1)..".png")
  end
 end
end
print("12 sheets")
