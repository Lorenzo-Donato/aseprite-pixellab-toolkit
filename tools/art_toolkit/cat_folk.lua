-- Base de 56 px por direção. Eixo dos olhos y=28, presas e focinho y=29..31.
local root=app.params.root.."/"
local faces={
{"....kkkkkk....","...kbbhhbbk...","..kbbshhsbbk..","..khbssssbbk..","..kbsbssbsbk..","..kdkbbbbkdk..",".kskeikkieksk.",".kbbhhpphhbbk.","kdsbwwrrwwbsdk",".kdwwwddwwwdk.","..kkwwwwwwkk..","....kddddk...."},
{".....kkkkkk...","....kbhhhbbk..","...kbbhshsbk..","...kbbssbsbk..","...kbsbbssbk..","...kdsbkkbkk..","..kbbskiebbek.","..kdsbbhhppwk.",".kdsbbwwwrrk..","..kddbbwddwk..","...kkddwwwk...",".....kkkkk...."},
{"....kkkkkk....","...kbhhhhbk...","..kbbbhssbbk..","..kbbbssbsbk..","..kdsbbbbssk..","..kbbssbbkkk..","..kdsbbbskiek.",".kdbbsbbhhppk.",".kdsbbbwwwwrrk","..kdddbbwwwwk.","...kkddwwwkk..",".....kkkkk...."},
{"....kkkkkk....","...kbbhhbbk...","..kbbssbsbbk..","..khbbssbbbk..","..kbssbbbsbk..","..kbbbbssbbk..",".kdsbbbbsbbk..",".kbbssbbbsdk..",".kddbbbsddk...","..kdddddddk...","...kkkkkkk...."},
{"....kkkkkk....","...kbbhhbbk...","..kbsbhhbsbk..","..khbssssbbk..","..kbbsbbsbbk..","..ksbbssbbsk..",".kbbssbbssbbk.",".kdsbbbbbbsdk.","kddbbssssbbddk",".kkddddddddkk.","...kkkkkkkk..."}}
local ears={"k..........k","khk......khk","khbk....kbhk","khpbk..kbphk","kbrb....brbk",".ks......sk."}
local colors={
{0xdc8b42,0xffbc65,0x884327,0x5c302c,0xade077,0xffe5b6},
{0x424052,0x686376,0x272635,0x22202e,0xffce57,0xe6dadd},
{0x959fae,0xcad3df,0x50586b,0x414154,0xc1df6b,0xeeeade},
{0xd5ad75,0xf2d29b,0x784a3e,0x563638,0x9cbfff,0xffe6ba}}
local function draw(im,lines,x0,y0,mirror,p,coat,face)
 for y,row in ipairs(lines) do
  for x=1,#row do
   local key=row:sub(x,x)
   if key==" " then key="d" end
   if face and coat==2 and y>=8 and x>=6 and x<=9 and key=="b" then key="w" end
   if face and coat==4 and y>=5 and y<=9 and key=="b" then key="s" end
   local c=p[key]
   if c then im:drawPixel(x0+(mirror and #row-x or x-1),y0+y-1,app.pixelColor.rgba(c>>16,(c>>8)&255,c&255,255)) end
  end
 end
end
local s=Sprite(448,56,ColorMode.RGB)
local face=s.layers[1];face.name="Faces"
local ear=s:newLayer();ear.name="Orelhas"
for i,c in ipairs(colors) do
 if i>1 then s:newEmptyFrame() end
 local p={b=c[1],h=c[2],s=c[3],d=c[4],e=c[5],w=c[6],k=0x191522,i=0x100f19,p=0xe79482,r=0x854353}
 local f=Image(448,56,ColorMode.RGB)
 local o=Image(448,56,ColorMode.RGB)
 for d=0,7 do
  local n=math.min(d,8-d)
  draw(f,faces[n+1],56*d+21,22,d>4,p,i,n<3)
  local a=n==2 and {"...k.....k..","...khk..kbk.","...khbkkbbk.","...khpbksbk.","...kbrb..bk.","....ks......"} or ears
  local ep=n>=3 and {k=p.k,h=p.b,s=p.d,b=p.s,p=p.b,r=p.s} or p
  draw(o,a,56*d+22,18,d>4,ep,i,false)
 end
 s:newCel(face,i,f)
 s:newCel(ear,i,o)
end
s:saveAs(root.."art_src/aseprite/cat_folk.aseprite")
print("Cat-folk",#s.frames,#s.layers)
