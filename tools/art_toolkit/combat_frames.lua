-- Aseprite -b --script-param root=. --script tools/art_toolkit/combat_frames.lua
local root=(app.params["root"] or ".").."/"
local function ink(s) return app.pixelColor.rgba(tonumber(s:sub(1,2),16),tonumber(s:sub(3,4),16),tonumber(s:sub(5,6),16),255) end
local dark=ink("180f22")
local gold=ink("ffc668")
local bone=ink("fff5d4")
local function round(x) return math.floor(x+.5) end
local function sheet(name,path,size,cols,rows,paint)
 local sprite=Sprite(size*cols,size*rows,ColorMode.RGB)
 sprite.layers[1].name=name
 local dst=sprite.cels[1].image
 for row=0,rows-1 do for col=0,cols-1 do
  local cell=Image(size,size)
  local function dot(x,y,color)
   x=round(x)+size//2 y=round(y)+size//2
   assert(x>=0 and y>=0 and x<size and y<size,"cell overflow: "..name)
   cell:drawPixel(x,y,color)
  end
  paint(dot,col,row)
  dst:drawImage(cell,Point(col*size,row*size))
 end end
 sprite:saveAs(root.."art_src/aseprite/"..name..".aseprite")
 sprite:saveCopyAs(root.."assets/"..path.."/"..name..".png")
 sprite:close()
end
local function impact(dot,f,kind)
 local rim=kind==0 and ink("52bfd2") or ink("c64735")
 local hot=kind==0 and ink("b6ffff") or gold
 local radius=({10,19,26,33})[f+1]
 for i=0,359 do
  local a=i*math.pi/180
  if (i+13)%60 < 51-f*9 then
   for w=-1,1 do
    local r=radius+w
    dot(math.cos(a)*r,math.sin(a)*r*(kind==0 and 1 or .58),w==0 and rim or dark)
   end
  end
 end
 for i=0,15 do
  local a=i*math.pi/8+(kind==0 and 0 or -.44)
  local ux,uy=math.cos(a),math.sin(a)
  local reach=(i%4==0 and 36 or (i%2==0 and 23 or 13+i%5))+f*3
  local start=({0,3,12,26})[f+1]
  for pass=1,2 do
   for j=start,reach do
    local w=math.floor((1-j/reach)*(i%4==0 and 5 or 2)/(1+f*.5))+(pass==1 and 1 or 0)
    for k=-w,w do
     local color=pass==1 and dark or (k==0 and f<=1 and bone or (k<0 and rim or hot))
     dot(ux*j-uy*k,uy*j+ux*k,color)
    end
   end
  end
 end
 if f<2 then for x=-7,7 do for y=-7,7 do
  if math.abs(x)+math.abs(y)<8 then dot(x,y,bone) end
 end end end
end
sheet("impactos","fx",96,4,2,impact)
local function bow(name,r,base,light)
 sheet(name.."_tensao","held",48,8,4,function(dot,d,f)
  local sx=({.3,.75,1,.75,.3,-.75,-1,-.75})[d+1]
  local tilt=({3,2,0,-2,-3,-2,0,2})[d+1]
  local len=r-(f==3 and 1 or 0)
  local function x(y)
   local t=math.abs(y)/len
   return tilt*y/len-sx*((5+f)*t*t+1.6*math.sin(t*math.pi*1.6)+1.52*t)
  end
  for y=-len,len do
   for i=-1,1 do for j=-1,1 do dot(x(y)+i,y+j,dark) end end
  end
  for y=-len,len do
   local t=math.abs(y)
   local a=x(y)
   local color=t<3 and ink("935034") or (t>=len-1 or t==3 or t==4) and gold or base
   dot(a,y,color)
   if t==len or t==3 or y==-4 then dot(a,y,bone)
   elseif t>4 and t<len-1 then
    local frac=a-math.floor(a)
    if frac>.22 and frac<.78 then dot(math.floor(a),y,frac<.5 and light or base) dot(math.ceil(a),y,frac<.5 and base or light)
    elseif y<0 then dot(a,y,light) end
   end
  end
 end)
end
bow("bow_short",11,ink("ac6035"),ink("edac61"))
bow("bow_long",18,ink("ae3741"),ink("ff926b"))
bow("bow",14,ink("975632"),ink("dfac75"))
print("OK: 96 poses, 8 impactos")
