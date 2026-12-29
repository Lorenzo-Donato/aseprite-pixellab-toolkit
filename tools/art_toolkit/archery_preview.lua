-- Aseprite timeline for the bow rig. Hero, armor and gear stay independent.
local base=app.params["root"].."/"
local function read(path)
  local file=assert(io.open(path,"r"))
  local result=json.decode(file:read("*a"))
  file:close()
  return result
end
local joints=read(app.params["joints"])
local poses=read(base.."data/archery.json").sockets
local bow=Image{fromFile=base.."assets/held/bow_short_tensao.png"}
local config=read(base.."data/held.json").bow_short
local sprite=Sprite(80,80,ColorMode.RGB)
local back=sprite.layers[1]
back.name="Arco • fundo"
sprite:deleteCel(sprite.cels[1])
local sources={}
for _,pair in ipairs({{"Pele","skin0"},{"Calças","leather_legs"},{"Botas","leather_boots"},{"Colete","leather_chest"},{"Luvas","leather_gloves"}}) do
  local layer=sprite:newLayer()
  layer.name=pair[1]
  table.insert(sources,{layer,Image{fromFile=base.."assets/archery/human/"..pair[2]..".png"}})
end
local front=sprite:newLayer()
front.name="Arco • frente"
local rig=sprite:newLayer()
rig.name="Esqueleto • guia"
local function round(x) return math.floor(x+.5) end
local function line(dst,a,b,color)
  local n=math.max(1,math.abs(a[1]-b[1]),math.abs(a[2]-b[2]))
  for i=0,n do
    local x=round(a[1]+(b[1]-a[1])*i/n)
    local y=round(a[2]+(b[2]-a[2])*i/n)
    dst:drawPixel(x,y,color)
  end
end
local rgba=app.pixelColor.rgba
local names={"S","SE","E","NE","N","NO","O","SO"}
for d=0,7 do
  for f=0,11 do
    local n=12*d+f+1
    if n>1 then sprite:newEmptyFrame() end
    sprite.frames[n].duration=({.08,.07,.06,.06,.06,.07,.24,.04,.06,.08,.08,.11})[f+1]
    for _,src in ipairs(sources) do
      local cell=Image(src[2],Rectangle(80*f,80*d,80,80))
      if not cell:isEmpty() then sprite:newCel(src[1],n,cell,Point(0,0)) end
    end
    local img=Image(80,80)
    local j=joints[n]
    for _,edge in ipairs({{1,2},{2,3},{3,4},{4,5},{2,6},{6,7},{7,8},{2,9}}) do
      line(img,j[edge[1]],j[edge[2]],rgba(103,240,255,255))
    end
    for i,p in ipairs(j) do
      img:drawPixel(p[1],p[2],rgba(255,100,67,255))
    end
    sprite:newCel(rig,n,img,Point(0,0))
    local s=poses[d+1][f+1]
    local stage=round(math.max(0,s.pull)*3)
    local half=config.half-(stage==3 and 1 or 0)
    local x,y=round(40+s.l[1]),round(64+s.l[2])
    local mid=x-config.sx[d+1]*(5+stage)
    local tilt=({3,2,0,-2,-3,-2,0,2})[d+1]
    local gear=Image(80,80)
    local knot=s.pull>=0 and {round(40+s.r[1]),round(64+s.r[2])} or {round(mid),y}
    for _,side in ipairs({-1,1}) do
      line(gear,knot,{round(mid+tilt*side),y+side*half},rgba(255,241,205,255))
    end
    gear:drawImage(Image(bow,Rectangle(d*48,stage*48,48,48)),Point(x-24,y-24))
    if s.pull>=0 then
      local len=19-s.pull*13
      line(gear,knot,{round(x+s.a[1]*len),round(y+s.a[2]*len)},rgba(241,174,92,255))
    end
    sprite:newCel(s.l[5]==1 and front or back,n,gear,Point(0,0))
  end
end
for d=0,7 do
  sprite:newTag(12*d+1,12*d+12).name=names[d+1]
end
rig.isVisible=false
sprite:saveAs(app.params["dest"])
print(#sprite.frames,#sprite.layers,#sprite.tags)
sprite:close()
