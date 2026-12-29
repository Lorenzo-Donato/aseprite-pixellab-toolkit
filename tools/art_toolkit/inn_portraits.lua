local root=app.params.root.."/"
local s=Sprite(64,72,ColorMode.RGB)
local actor=s.layers[1];actor.name="Retrato"
local light=s:newLayer();light.name="Luz de vela"
local pc=app.pixelColor
local ids={"skarg","victorio","odran","dalva","nesk"}
for i,name in ipairs({"skarg","victorio","guard","merchant","dweller"}) do
 local src=Image{fromFile=root.."assets/characters/"..name.."/base.png"}
 if i>1 then s:newEmptyFrame() end
 local base=Image(64,72,ColorMode.RGB)
 local rim=Image(64,72,ColorMode.RGB)
 local function at(x,y)
  if y<0 then return 0 end
  return src:getPixel(x,y)
 end
 local top=65
 for y=0,54 do for x=24,55 do if pc.rgbaA(at(x,y))>0 then top=math.min(top,y) end end end
 for x=0,63 do for y=0,71 do
  local u,v=x//2+24,y//2+top-3
  local a=at(u,v)
  local dx,dy=x%2*2-1,y%2*2-1
  local b,c=at(u+dx,v),at(u,v+dy)
  if b==c and b~=at(u-dx,v) and c~=at(u,v-dy) then a=b end
  if pc.rgbaA(a)>0 then
   base:drawPixel(x,y,a)
   if x<30 and (pc.rgbaA(at(u-1,v))==0 or pc.rgbaA(at(u,v-1))==0) and (dx==-1 or dy==-1) then
    rim:drawPixel(x,y,pc.rgba(181,113,67,255))
   end
  end
 end end
 s:newCel(actor,i,base)
 s:newCel(light,i,rim)
 local tag=s:newTag(i,i);tag.name=ids[i]
end
for i,tag in ipairs(s.tags) do tag.toFrame=s.frames[i] end
s:saveAs(root.."art_src/aseprite/rostos_trov.aseprite")
print(#s.frames,#s.tags)
