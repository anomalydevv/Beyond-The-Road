"""Small forward renderer. All distances and falloff radii are in metres."""

from .actors import BONE_ROWS

VS = """#version 330
in vec3 vertexPosition;
in vec4 vertexColor;
in vec3 vertexNormal;
in vec2 vertexTexCoord;
uniform vec4 bones[BONE_ROWS];
out float decay;
uniform mat4 mvp, matModel;
out vec4 col;
out vec3 pos, norm, local;
out vec2 panelUV;
void main(){
    decay=0.;
    vec4 point=vec4(vertexPosition,1);
    mat3 axes=mat3(matModel);
    if(round(vertexColor.a*255.)==230.){
        decay=bones[BONE_ROWS-1].x;
        int k=int(vertexTexCoord.x);
        int i=(k/64)*3, j=(k%64)*3;
        float t=vertexTexCoord.y;
        vec4 x=mix(bones[i],bones[j],t);
        vec4 y=mix(bones[i+1],bones[j+1],t);
        vec4 z=mix(bones[i+2],bones[j+2],t);
        point=vec4(dot(x,point),dot(y,point),dot(z,point),1.);
        point.y-=.14*smoothstep(.38,1.,decay);
        axes*=transpose(mat3(x.xyz,y.xyz,z.xyz));
    }
    gl_Position=mvp*point;
    pos=(matModel*point).xyz;
    // Correct normals when a reaching arm stretches on just one axis.
    norm=axes*(vertexNormal/vec3(dot(axes[0],axes[0]),dot(axes[1],axes[1]),dot(axes[2],axes[2])));
    // Decals store their local ellipse coordinates in the normal attribute.
    if(round(vertexColor.a*255.)==239.) norm=vertexNormal;
    local=vertexPosition;
    vec3 axis=abs(vertexNormal);
    panelUV=axis.y>.69?local.xz:(axis.x>axis.z?local.zy:local.xy);
    panelUV+=vec2(dot(vertexColor.rgb,vec3(12.1,16.,1.)),vertexColor.r*2.67);
    col=vertexColor;
    if(round(vertexColor.a*255.)==230.) col.a=231./255.;
}""".replace("BONE_ROWS", str(BONE_ROWS))

EROSION = """
in float decay;
in vec3 local;
float rotField(){
    vec3 p = local*vec3(15.,19.,17.);
    float patchiness = sin(p.x+sin(p.z))*cos(p.y+p.z*.7);
    vec3 cell = fract(floor(p*5.)*.1031);
    cell += dot(cell,cell.yzx+33.33);
    float speck = fract((cell.x+cell.y)*cell.z);
    float field = .5+.24*patchiness+.5*(speck-.5);
    if(decay>.57+.42*field) discard;
    return field;
}
"""

DEPTH = (
    """#version 330
"""
    + EROSION
    + """
in vec3 pos;
in vec4 col;
uniform vec4 centre, keyLight;
out vec4 finalColor;
void main(){
    float tag=round(col.a*255.);
    if(decay>0.) rotField();
    // The road receives shadows. Excluding its coplanar paint prevents self-shadowing.
    if(tag==248. || tag==249. || tag==236. || (keyLight.w>0.5 && pos.y>5.7)) discard;
    // Store linear depth in two colour channels of a regular render target.
    float z=clamp(.5-dot(pos-centre.xyz,keyLight.xyz)/128.,0.,1.);
    float high=floor(z*255.);
    finalColor=vec4(high/255., z*255.-high,0.,1.);
}"""
)

COMMON = """
float hash(vec2 p){
    vec3 t=fract(p.xyx*.1031);
    t+=dot(t,t.yzx+33.33);
    return fract((t.x+t.y)*t.z);
}
#ifdef WORLD
uniform sampler2D noiseMap;
float noise(vec2 p){ return texture(noiseMap,(p+.5)/256.).r; }
#else
float noise(vec2 p){
    vec2 q=floor(p), f=fract(p); f=f*f*(3.-2.*f);
    return mix(mix(hash(q),hash(q+vec2(1,0)),f.x),mix(hash(q+vec2(0,1)),hash(q+1.),f.x),f.y);
}
#endif
vec3 horizon(float day, float dusk){
    return mix(vec3(.065,.105,.18),mix(vec3(.92,.832,.697),vec3(1.,.585,.319),dusk),day);
}
"""

SKY_VS = """#version 330
in vec3 vertexPosition;
uniform mat4 mvp;
void main(){
    gl_Position=mvp*vec4(vertexPosition,1.);
    gl_Position.z=gl_Position.w*.99999995;
}"""
SKY = (
    """#version 330
out vec4 finalColor;
uniform vec4 screen, direction, skySun, climate, squall, hazard;
"""
    + COMMON
    + """
void main(){
    vec2 uv=(gl_FragCoord.xy-.5*screen.xy)/screen.z;
    vec3 ray=normalize(vec3(direction.x*direction.w,direction.z,-direction.y*direction.w)
        +uv.x*vec3(direction.y,0.,direction.x)
        +uv.y*vec3(-direction.x*direction.z,direction.w,direction.y*direction.z));
    float day=skySun.w, dusk=screen.w;
    float h=max(0.,ray.y);
    float facing=dot(ray,skySun.xyz);
    vec3 top=mix(vec3(.013,.024,.074),mix(vec3(.13,.415,.625),vec3(.243,.236,.419),dusk),day);
    vec3 fog=horizon(day,dusk);
    vec3 sky=mix(fog,top,1.-exp(-4.35*h));
    if(day<1. && h>.012){
        vec2 p=ray.xz/(ray.y+.95)*315.;
        float spark=hash(floor(p));
        if(spark>.993)
            sky+=vec3(.91,.95,1.)*(1.-day)*smoothstep(.04,.31,h)*
                (1.-smoothstep(.0,.38,length(fract(p)-.5)))*(.54+spark*.3);
    }
    if(day>.04 && h>.015){
        vec2 p=ray.xz/(h+.025)*vec2(1.9,4.1);
        float cloud=noise(p)*.66+noise(p*2.3)*.24+noise(p*5.8)*.10;
        sky=mix(sky,mix(vec3(.99,.925,.845),vec3(1.,.57,.306),dusk),
            smoothstep(.53,.88,cloud)*smoothstep(.02,.32,h)*.51*day);
    }
    float sun=max(0.,facing);
    vec3 warmth=mix(vec3(1.,.924,.708),vec3(1.,.51,.19),dusk);
    sky+=warmth*(pow(sun,7.)*.18+pow(sun,195.)*.44)*day;
    sky=mix(sky,vec3(1.,.987,.91),smoothstep(.99938,.99954,sun)*smoothstep(-.07,.01,skySun.y));
    float moon=max(0.,-facing);
    sky+=vec3(.3,.41,.59)*(pow(moon,72.)*.44+smoothstep(.99955,.99962,moon)*1.4)*(1.-day);
    if(climate.x>.001){
        vec2 flow=ray.xz/(h+.12)*vec2(1.35,2.2)+vec2(squall.x*.035,squall.x*.011);
        float layer=noise(flow)*.57+noise(flow*2.47)*.27+noise(flow*6.8)*.16;
        vec3 cloud=mix(vec3(.039,.058,.104),vec3(.62,.696,.755),day);
        cloud*=1.-(.28+.44*climate.z)*smoothstep(.04,.66,h)*(.68+layer*.69);
        cloud+=vec3(.16,.166,.21)*(layer-.5)*smoothstep(.0,.14,h);
        sky=mix(sky,cloud,climate.x*.97);
        sky+=vec3(.37,.44,.65)*squall.y*(.43+layer);
        if(squall.y>.02 && ray.y>.014 && ray.y<.52){
            // A branched discharge has one fixed bearing for the entire flash.
            float t=h*100.;
            float bearing=atan(ray.x,-ray.z);
            float jitter=noise(vec2(t*.39,squall.w))-.5;
            float line=.074*sin(t*.134)+.048*jitter+.019*(noise(vec2(t*1.8,squall.w))-.5);
            float offset=sin(bearing-squall.w)-line;
            float branch=offset-.013*max(0.,25.-t)+.029*jitter;
            float core=exp(-abs(offset)*428.);
            core+=.52*exp(-abs(branch)*530.)*smoothstep(10.,23.,t)*(1.-step(25.,t));
            float fade=smoothstep(.014,.085,h)*(1.-smoothstep(.28,.52,h));
            sky+=vec3(.7,.80,1.)*fade*squall.y*(2.6*core+.54*exp(-abs(offset)*7.))*step(0.,cos(bearing-squall.w));
        }
    }
    if(hazard.x>0.){
        float streak=noise(ray.xy*vec2(8.,56.)+vec2(squall.x*3.,0.));
        sky=mix(sky,vec3(.91,.62,.34)*(.14+.86*day),hazard.x*(.82+.15*streak));
    }
    finalColor=vec4(sky,1.);
}"""
)

FS = (
    """#version 330
#define WORLD
in vec4 col;
"""
    + EROSION
    + """
in vec3 pos, norm;
in vec2 panelUV;
out vec4 finalColor;
uniform vec4 eyeDay, sunFog, sunDir, carPose, carSize, lamps;
uniform vec4 contactPatch[3];
uniform vec4 beams[4], pairs[4], pitches;
uniform vec4 domePos[4], domeRight[4], domeBack[4];
uniform vec4 centre, keyLight, stopLight, firepit, hazard;
uniform sampler2D texture0, rearView, stickerMap;
uniform vec4 stickerUV;
uniform vec4 mirrors, finish, climate, squall;
"""
    + COMMON
    + """
float occlusion(vec3 p,vec3 n){
    if(centre.w<=0.) return 0.;
    vec3 delta=p-centre.xyz;
    vec3 right=normalize(cross(vec3(0,1,0),keyLight.xyz));
    vec3 up=cross(keyLight.xyz,right);
    vec2 uv=vec2(dot(delta,right),dot(delta,up))*centre.w+.5;
    float border=max(abs(uv.x-.5),abs(uv.y-.5));
    if(border>.495) return 0.;
    float alpha=abs(dot(keyLight.xyz,n));
    vec2 slope=vec2(dot(n,right),dot(n,up))*sign(dot(n,keyLight.xyz))/max(.1,alpha);
    float bias=(.009+.013*(1.-alpha))/128.;
    float z=.5-dot(delta,keyLight.xyz)/128.-bias;
    float occ=0.;
    vec2 size=1./vec2(textureSize(texture0,0));
    vec2 f=fract(uv/size-.5);
    for(int j=0;j<2;j++)for(int i=0;i<2;i++){
        vec2 offset=vec2(i,j);
        vec2 weight=mix(1.-f,f,offset);
        vec2 sampleZ=texture(texture0,uv+(offset-f)*size).rg;
        float dz=dot((offset-f)*size,slope)/(centre.w*128.);
        occ+=weight.x*weight.y*step(dot(sampleZ,vec2(1.,1./255.)),z+dz);
    }
    return occ*(1.-smoothstep(.37,.495,border));
}

float headlamps(vec3 v,vec4 beam,vec4 bulbs,float slope){
    vec2 q=v.xz-beam.xz;
    float z=dot(q,vec2(beam.w,-bulbs.w));
    if(z<0. || z>61.)return 0.;
    float x=dot(q,vec2(bulbs.w,beam.w));
    vec2 offset=abs(x+vec2(bulbs.x,-bulbs.x));
    float width=.19+.27*z;
    vec2 profile=1.-smoothstep(vec2(.18*width),vec2(width),offset);
    float dy=v.y-beam.y+.039*z-slope*z;
    float cut=1.-smoothstep(.02+.031*z,.21+.067*z,dy);
    cut*=smoothstep(-.39-.32*z,-.14-.066*z,dy);
    return dot(profile,bulbs.yz)*cut*(1.-smoothstep(1.,61.,z))/(1.+.024*z);
}

void main(){
    float tag=round(col.a*255.);
    if((tag==235. || tag==234.) && mirrors.x>.5 && length(eyeDay.xyz-pos)<1.66){
        // A shared rear frustum feeds both wing mirrors and the central glass.
        vec2 q;
        if(tag==235.){
            q=local.xy/(vec2(.278,.079)*mirrors.y)*vec2(.77,.85);
        }else{
            float s=sign(local.x);
            q=vec2((local.x-s*.196)/.169,(local.y-mirrors.z)/.092)*vec2(.32,.72);
            q.x+=.312*s;
        }
        vec3 rear=texture(rearView,clamp(vec2(.5-q.x,.5+q.y),.005,.995)).rgb;
        finalColor=vec4(rear*vec3(.845,.913,.963)+vec3(.038,.058,.064),1.);
        return;
    }
    if(tag==218. || tag==219.){
        float h=local.y;
        vec2 axis=local.xz-vec2(1.75*sin(h*.074)+h*.084,0.);
        float a=atan(axis.y,axis.x)+hazard.z*(h*.094-squall.x*(tag==219.?1.59:1.26));
        vec2 swirl=vec2(cos(a),sin(a));
        vec2 f=swirl*6.+vec2(.21,-.89)*(h-squall.x*3.);
        float billow=.48*noise(f*.36)+.33*noise(f)+.19*noise(f*3.6);
        float band=.5+.5*sin(6.*a+billow*8.+h);
        float light=.34+.31*billow+.1*band+.18*dot(normalize(axis),vec2(.63,.77));
        vec3 tint=mix(vec3(.68,.49,.32),vec3(.56,.61,.68),smoothstep(0.,18.,h));
        tint*=light*(.31+.69*eyeDay.w)+.18*squall.y;
        float fade=(1.-smoothstep(57.,115.,h))*(1.-smoothstep(190.,375.,length(pos-eyeDay.xyz)));
        float density=tag==218.?.64+.33*billow:(.1+.54*billow)*smoothstep(.17,.73,billow);
        float rim=abs(dot(normalize(norm),normalize(eyeDay.xyz-pos)));
        density*=smoothstep(.04,.72,rim+.21*(billow-.52));
        finalColor=vec4(tint,fade*density*hazard.y);
        return;
    }
    if(tag==233.){
        vec2 q=local.xy*vec2(1.,1.45);
        float r=dot(q,q);
        float core=exp(-24.*r);
        float halo=exp(-5.5*r);
        float a=clamp(.54*core+.25*halo,0.,.8)*(1.-.81*eyeDay.w);
        finalColor=vec4(col.rgb,a);
        return;
    }
    if (tag==239.){
        float edge=dot(norm.xy,norm.xy);
        finalColor=vec4(.062,.044,.035,.56*(1.-smoothstep(.13,1.,edge)));
        return;
    }
    vec3 v=pos-eyeDay.xyz;
    float d=length(v), day=eyeDay.w, dusk=sunDir.w;
    vec3 n=normalize(norm);
    if(dot(n,v)>0. && tag!=248. && tag!=249. && tag!=236.) n=-n;
    vec3 V=-v/max(.001,d);
    vec3 refl=reflect(-V,n);
    float facing=clamp(dot(n,V),0.,1.);
    float rim=pow(1.-facing,3.);
    vec3 base=col.rgb;
    // Only the green zombie skin receives clothing. Players are solid white.
    if(tag==231. && base.g>base.r && base.g>.4){
        float u=abs(local.x), h=local.y;
        if(h<.158) base=vec3(.27,.18,.13);
        else if(h<.53 && u<.36) base=vec3(.28,.21,.16);
        else if(h>=.53 && h<1.17 && u<.645){
            base=vec3(.38,.22,.15)*(.66+.44*noise(local.xy*17.));
            if(h<.587 || u>.595 || (u<.012 && local.z<0.)) base=vec3(.21,.16,.17);
        }
    }
    if(decay>0.){
        float field=rotField();
        float stain=smoothstep(.025,.34,decay-.29*field);
        vec3 dry=mix(vec3(.105,.079,.048),vec3(.52,.39,.225),field);
        base=mix(base,base*.32+dry*.54,stain);
        base=mix(base,dry,smoothstep(.38,.79,decay)*.8);
    }
    float alpha=1.;
    vec2 uv=local.xz+local.y*vec2(.72,1.13);
    float grain=hash(floor(uv*184.))-.5;
    float near=1.-smoothstep(9.,41.,d);
    float gloss=0.;
    float dust=0.;
    vec3 wp=vec3(pos.x,pos.y,pos.z+sunFog.z);
    vec2 room=vec2(18.,13.)-abs(wp.xz);
    float indoor=smoothstep(-.12,.25,min(room.x,room.y))*(1.-smoothstep(6.9,7.07,pos.y));
    if(tag==254.){
        if(finish.r>0.) base=finish.rgb;
        if(finish.w>.5 && abs(local.x)<.05){
            vec2 d=vec2(local.z-.47,local.y-.225);
            if(finish.w<1.5 && abs(d.x)<.31 && abs(d.y)<.108){
                float tile=mod(floor(d.x/.103)+floor(d.y/.108),2.);
                base=mix(vec3(.05),vec3(.97,.95,.88),tile);
            }
            if(finish.w>1.5 && abs(d.x)<.32){
                float y=d.y+.25*d.x-sign(d.x)*.048;
                if(abs(y)<.064*(1.-abs(d.x)*2.9))base=vec3(1.,.74,.055);
            }
        }
        // Rust has a broad weather front, chipped edges and a brighter oxidised rim.
        vec2 panel=panelUV+vec2(lamps.z*step(1.1,lamps.z),.827);
        float p=noise(panel*vec2(2.55,4.8))*.45+noise(panel*12.7)*.33+noise(panel*49.8)*.22+grain*.067;
        p+=.061*(1.-smoothstep(.0,.38,local.y))-.043;
        float rust=smoothstep(.608,.718,p);
        float chip=(smoothstep(.594,.626,p)-rust)*lamps.w;
        rust*=lamps.w;
        base=mix(base,vec3(.823,.403,.168),chip*.79);
        base=mix(base,mix(vec3(.48,.209,.096),vec3(.202,.085,.04),smoothstep(.64,.78,p)),rust);
        dust=1.-smoothstep(.13,.84,local.y);
        base=mix(base,vec3(.579,.377,.221),.11*dust)+grain*.044*near;
        if(stickerUV.z!=0.){
            vec2 q=stickerUV.x==0.?local.xz:local.zy;
            vec2 st=(q-stickerUV.xy)*stickerUV.zw+.5;
            if(all(greaterThanEqual(st,vec2(0.))) && all(lessThanEqual(st,vec2(1.)))){
                vec4 ink=texture(stickerMap,st);
                base=mix(base,ink.rgb,ink.a);
                rust*=1.-ink.a;
            }
        }
        gloss=(1.-rust)*.335;
    }else if(tag==253.){
        vec2 p=abs(n.y)>.7?local.xz:vec2(abs(n.x)>.7?local.z:local.x,local.y);
        float vein=abs(noise(p*vec2(.24,.36)+noise(p*1.52)*.23+noise(p*6.)*.05)-.54);
        base-=.077*exp(-vein*61.)+.061*noise(p*.87);
        vec2 scale=p*.5;
        vec2 seam=abs(fract(scale+.5)-.5)/max(fwidth(scale),vec2(.0018));
        base*=.84+.16*smoothstep(.0,.86,min(seam.x,seam.y));
        gloss=.126;
    }else if(tag==251. || tag==226.){
        if(d<.22) { finalColor=vec4(0.); return; }
        gloss=.55;
        base=mix(vec3(.127,.275,.298),vec3(.395,.587,.642),.5+.5*refl.y);
        alpha=mix(.067,.324,smoothstep(.79,2.55,d))+.39*rim;
        if((climate.y>.015 || tag==226.) && d<7.){
            vec2 plane=(tag==226. || abs(n.z)>.51) ? vec2(local.x,length(local.yz)) : local.zy;
            float water=climate.y*(1.-indoor);
            if(tag==226.){
                // Two parallel, rubber-edged blades move on the actual windshield plane.
                float angle=.074+smoothstep(.012,.14,water)*(.5-.5*cos(squall.x*5.62))*1.92;
                vec2 axis=vec2(cos(angle),sin(angle));
                for(int i=0;i<2;i++){
                    vec2 arm=plane-vec2(-.515+float(i)*.71,.017);
                    float len=length(arm);
                    float theta=atan(arm.y,arm.x);
                    if(theta>.038 && theta<2.01 && len<.607){
                        water*=.08+.45*smoothstep(0.,1.64,abs(angle-theta));
                    }
                    float blade=length(arm-axis*clamp(dot(arm,axis),0.,.592));
                    if(blade<.0085 && d<3.5){
                        finalColor=vec4(.058,.07,.08,.94);return;
                    }
                }
            }
            vec2 bead=plane*vec2(62.,52.);
            bead.y+=squall.x*.31;
            bead.x+=.19*sin(bead.y*2.41);
            vec2 cell=floor(bead);
            float h=hash(cell);
            vec2 q=fract(bead)-(.16+.68*vec2(hash(cell+7.),hash(cell-13.)));
            q.y*=.56+.43*h;
            float radius=.043+.102*hash(cell-4.);
            float drop=(1.-smoothstep(radius*.65,radius,length(q)))*step(.54,h)*water;
            alpha+=drop*.62;
            base+=vec3(.62,.75,.83)*drop*(.66+2.9*q.y);
        }
    }else if(tag==247. || tag==245. || tag==234. || tag==235.){
        gloss=tag==247.?.62:.35;
        base*=.88;
    }else if(tag==246.){
        base+=grain*.029*near;
        if(abs(n.y)+abs(n.z)>.79 && d<9.){
            vec2 q=vec2(local.x*34.,atan(local.y,local.z)*7.639+abs(local.x)*8.);
            base*=.64+.36*smoothstep(.0,.16,abs(fract(q.y)-.5));
        }
    }else if(tag==249.){
        float mark=noise(local.xz*vec2(.65,.075)+vec2(.0,12.));
        base*=1.-.134*mark;
        if(d<48.){
            base+=.061*grain*near;
            float crack=abs(noise(local.xz*.28+noise(local.xz*2.)*.17)-.51);
            if(mark>.57)base*=1.-.39*exp(-crack*144.);
        }
        gloss=.024;
    }else if(tag==248. && d<154.){
        base*=.88+.15*noise(local.xz*.282);
        base+=grain*.05*near;
    }else if(tag==229.){
        base+=grain*.019+.04*rim;
        gloss=.115+.08*rim;
    }else if(tag==228.){
        float ring=sin(410.*length(local.xy+vec2(.019,.064))+9.*noise(local.yz*vec2(36.,4.)));
        base*=.78+.13*ring+.19*noise(local.yz*vec2(145.,6.));
        gloss=.058;
    }else if(tag==227.){
        float radius=length(local.xy-vec2(0.,.108))/.028;
        base=mix(vec3(.012,.029,.05),vec3(.18,.54,.54),.5+.5*refl.y);
        base*=1.-.83*smoothstep(.55,1.,radius);
        base+=vec3(.23,.16,.07)*pow(max(0.,1.-abs(radius-.84)*14.),2.);
        gloss=.27;
    }else if(tag>=221. && tag<=225.){
        // UVs follow the dominant face axis, including the sides of a house.
        vec2 q=abs(n.y)>.62?local.xz:(abs(n.x)>.65?local.zy:local.xy);
        if(tag==224.){
            base*=.925+.13*noise(q*2.6)+.065*grain*near;
            base*=1.-.09*smoothstep(.62,.95,noise(q*vec2(8.,.72)));
        }else if(tag==222. || tag==223.){
            vec2 tile=q*(tag==222.?vec2(2.7,6.6):vec2(2.45,3.85));
            tile.x+=.5*mod(floor(tile.y),2.);
            vec2 edge=.5-abs(fract(tile)-.5);
            float grout=1.-smoothstep(.012,.05,min(edge.x,edge.y));
            base*=.8+.33*hash(floor(tile))+.088*grain*near;
            base=mix(base,tag==222.?vec3(.66,.57,.46):base*.33,grout*near);
            if(tag==223.)base*=.79+.21*fract(tile.y);
        }else{
            if(tag==221.)q=q.yx;
            float board=floor(q.y*4.6);
            float rings=q.y*130.+6.*noise(q*vec2(1.4,11.))+1.8*sin(q.x*4.);
            base*=.82+.24*hash(vec2(board,1.))+.07*sin(rings)*near+.08*grain*near;
            base*=1.-.39*(1.-smoothstep(.01,.056,fract(q.y*4.6)))*near;
            gloss=.058;
        }
    }else if(tag==242.){
        base*=.79+.31*noise(uv*vec2(16.,2.5));
    }else if(tag==241.){
        base+=grain*near*.053;
    }else if(tag==240.){
        base*=.77+.28*noise(local.xy*vec2(.39,2.1));
    }
    vec3 sun=sunDir.xyz;
    float direct=max(0.,dot(n,sun));
    float occ=occlusion(pos,n);
    // Smooth character surfaces need a soft terminator between shadow texels.
    if(tag==231.) occ=mix(.46,occ,smoothstep(.0,.76,direct));
    vec3 env=mix(vec3(.198,.245,.361),vec3(.519,.591,.692),day)*(.878+.215*n.y);
    vec3 warm=mix(vec3(1.,.845,.613),vec3(1.,.46,.192),dusk);
    vec3 light=env+day*warm*direct*(1.-occ)*.803;
    float spec=pow(max(0.,dot(refl,sun)),48.)*day*(1.-occ);
    vec3 sky=mix(vec3(.475,.334,.233),vec3(.655,.826,1.),smoothstep(-.25,.37,refl.y))*(.16+.84*day);
    if(climate.x>0. || climate.w>0.){
        light=mix(light,env*vec3(.73,.85,1.02)+vec3(.065)*day,climate.x*.91);
        light+=vec3(.52,.59,.79)*squall.y;
        sky=mix(sky,vec3(.39,.46,.56)*(.27+.73*day),climate.x);
        spec*=1.-.88*climate.x;
        float wet=climate.w*(1.-indoor);
        if(tag==249. || tag==236.){
            float patches=smoothstep(.21,.79,noise(wp.xz*vec2(.59,.17))+.16*grain);
            base*=1.-.43*wet;
            gloss+=wet*(.1+.56*patches);
            if(d<35. && climate.y>.0){
                vec2 ring=wp.xz*3.;
                vec2 cell=floor(ring);
                float seed=hash(cell);
                float phase=fract(squall.x*(1.38+seed)+hash(cell-34.));
                vec2 centre=.32+.36*vec2(hash(cell+4.),hash(cell-78.));
                float ripple=abs(length(fract(ring)-centre)-.31*phase);
                spec+=.52*patches*climate.y*(1.-smoothstep(.008,.04,ripple))*(1.-phase)*step(.28,seed);
            }
        }else if(tag==248.){base*=1.-.35*wet;}
        else if(tag==254.){ gloss+=.21*wet; base*=1.-.096*wet; }
    }
    if(indoor>0.){
        // Sample the nearest strip in the regular ceiling array. Cost stays fixed for 20 fixtures.
        vec2 strip=clamp(round((wp.xz-vec2(4.,-1.))/vec2(8.,5.)),vec2(-2.,-2.),vec2(1.,2.))*vec2(8.,5.)+vec2(4.,-1.);
        vec3 L=vec3(strip.x,6.16,strip.y)-wp;
        float soft=1./(1.+.051*dot(L.xz,L.xz));
        float top=max(0.,dot(n,normalize(L)));
        float ao=smoothstep(.0,1.33,min(room.x,room.y)+.69);
        vec3 hall=vec3(.422,.46,.497)*(.87+.13*n.y)
                 +vec3(.583,.618,.64)*(.16+top*.84)*soft;
        hall+=vec3(.129,.121,.102)*max(0.,-n.y);
        hall*=.85+.15*ao;
        hall*=.74+.26*smoothstep(.015,.53,wp.y+abs(n.y));
        hall*=1.-(.16+.23*abs(n.y))*occ;
        // Warm sunlight projected through the clerestory's actual mullion spacing.
        float across=room.x/max(.13,abs(sun.x));
        float lit=step(0.,sun.x*wp.x);
        vec2 win=vec2(wp.z+across*sun.z,wp.y+across*max(.0,sun.y));
        float pane=1.-smoothstep(.84,1.12,abs(win.y-4.07));
        pane*=smoothstep(.0,.18,abs(win.y-4.07));
        pane*=1.-smoothstep(2.28,2.63,abs(mod(win.x,6.)-3.));
        pane*=smoothstep(.01,.19,abs(mod(win.x+.62,1.24)-.62));
        hall+=warm*day*(direct+.18)*lit*pane*.65;
        hall+=vec3(.18,.182,.166)*day*(1.-smoothstep(.1,8.,room.x));
        float shine=pow(max(0.,dot(refl,normalize(L))),29.);
        spec=mix(spec,shine*.74,indoor);
        sky=mix(sky,mix(vec3(.12,.174,.177),vec3(.658,.787,.824),smoothstep(-.47,.6,refl.y)),indoor);
        if(gloss>.04 && refl.y>.01){
            vec2 hit=wp.xz+refl.xz*(6.16-wp.y)/refl.y;
            vec2 grid=abs(mod(hit+vec2(0.,3.5),vec2(8.,5.))-vec2(4.,2.5));
            float stripReflection=(1.-smoothstep(1.45,2.16,grid.x))*(1.-smoothstep(.13,.45,grid.y));
            spec+=stripReflection*(.28+.53*abs(n.y))*(1.-smoothstep(12.,19.,length(hit*.92)));
        }
        light=mix(light,hall,indoor);
    }
    if(sunFog.w>.5 && d<36.){
        for(int i=0;i<int(sunFog.w);++i){
            vec3 L=domePos[i].xyz-pos;
            float r2=dot(L,L);
            if(r2>7.) continue;
            vec3 side=domeRight[i].xyz, back=domeBack[i].xyz;
            float depth=dot(L,cross(back,side));
            float width=domePos[i].w;
            // Clip the warm pool at the roof, sills, doors and windscreen.
            float mask=smoothstep(-.02,.09,depth)*(1.-smoothstep(width-.22,width,abs(dot(L,side))));
            mask*=1.-smoothstep(domeRight[i].w-.08,domeRight[i].w+.1,depth);
            mask*=1.-smoothstep(domeBack[i].w-.06,domeBack[i].w+.12,dot(L,back));
            float diffuse=.34+.66*max(0.,dot(n,L)*inversesqrt(.001+r2));
            light+=vec3(1.,.775,.48)*mask*diffuse*(1.-smoothstep(2.,7.,r2))
                   *min(3.5,1.8*domeRight[i].w)/(1.+1.2*r2);
        }
    }
    if(firepit.w>0.){
        vec3 L=firepit.xyz-pos;
        light+=vec3(1.,.35,.054)*firepit.w*(.26+.74*max(0.,dot(n,normalize(L))))/(1.+.38*dot(L,L));
    }
    if(stopLight.w>0.){
        vec3 L=stopLight.xyz-pos;
        L.x=sign(L.x)*(abs(L.x)-2.62);
        float power=max(0.,dot(n,normalize(L)))/(1.+.11*dot(L,L));
        light+=vec3(.969,.814,.567)*power*stopLight.w;
    }
    if(sunFog.x>.5 && d<91.){
        float intensity=0.;
        for(int i=0; i<int(sunFog.x); ++i){
            intensity+=headlamps(pos,beams[i],pairs[i],pitches[i]);
        }
        light+=vec3(1.,.881,.654)*min(intensity,2.2)*mix(1.32,.28,day);
    }
    if((tag==253. && abs(n.y)>.85 && local.y<.05) || tag==249. || tag==248. || tag==236.){
        vec2 rel=pos.xz-carPose.xy;
        vec2 p=vec2(dot(rel,carPose.zw),dot(rel,vec2(-carPose.w,carPose.z)));
        if(carSize.w>.5){
            float shade=0.;
            for(int i=0;i<3;i++){
                vec4 patchData=contactPatch[i];
                vec2 radius=i==2?vec2(.48,.91):vec2(i==0?.161:.192,.29);
                vec2 q=(p-patchData.xy)/(radius*(1.+patchData.w*.48));
                shade=max(shade,patchData.z*(i==2?.53:.78)*exp(-2.5*dot(q,q)));
            }
            light*=1.-shade;
        }else if(carSize.w==0.){
            vec2 edge=abs(p)-carSize.xy;
            float shadow=1.-smoothstep(-.21,.51,max(edge.x,edge.y));
            vec2 gap=abs(p)-carSize.xy*vec2(.9,.63);
            float wheels=1.-smoothstep(.047,.34,length(gap*vec2(1.42,1.)));
            light*=1.-max(shadow*.49,wheels*.86);
        }
        if(carSize.z>.0){
            float rear=length(vec2(abs(p.x)-carSize.x*.76,p.y-carSize.y-.41));
            light+=vec3(.728,.025,.005)*carSize.z*(1.-smoothstep(.0,1.23,rear));
        }
    }
    vec3 rgb=base*light;
    rgb=mix(rgb,sky,gloss*(.19+.78*rim)) + gloss*spec*vec3(.96,.964,.901);
    if(tag==231. && base.r>base.g){
        vec2 weave=vec2(local.x+.45*local.z,local.y)*410.;
        rgb*=.93+.07*sin(weave.x)*sin(weave.y)+grain*.09;
    }
    if(tag==231.){
        float soft=max(0.,dot(n,vec3(-.39,.76,-.51)));
        rgb+=base*(.09+.14*soft+.075*rim)*(.25+.75*max(day,indoor));
        if(base.r<.1) rgb+=vec3(.42*pow(max(0.,dot(refl,vec3(-.39,.76,-.51))),24.)+.05*rim);
    }
    if(tag==252.)rgb=base*1.21;
    if(tag==250.)rgb=base;
    if(tag==243.)rgb=mix(vec3(.063,.132,.194),vec3(.82,.924,.954),day);
    if(tag==245. && lamps.x>.5)rgb=vec3(1.,.968,.772);
    if(tag==244.)rgb+=vec3(1.4,.135,.019)*lamps.y;
    if(tag==232. && lamps.z>.5)rgb=vec3(1.,.957,.821);
    // Soft shoulder on highlights keeps white marble and chrome distinct.
    rgb=min(rgb,.82)+.18*(1.-exp(-max(vec3(0.),rgb-.82)*5.555));
    float depth=max(0.,d-34.)/sunFog.y;
    float haze=1.-exp(-depth*(1.34+.46*dusk));
    float fog=mix(haze,1.,smoothstep(.72,.96,depth));
    vec3 mist=mix(horizon(day,dusk),mix(vec3(.04,.06,.105),vec3(.62,.696,.755),day),climate.x);
    fog=max(fog,1.-exp(-max(0.,d-7.)*climate.y*(.004+.009*climate.z)));
    if(hazard.x>0.){
        float grit=noise(wp.xz*.23+vec2(squall.x*3.,0.));
        float veil=1.-exp(-max(0.,d-2.)*hazard.x*(.027+.019*grit));
        mist=mix(mist,vec3(.91,.62,.34)*(.14+.86*day),hazard.x);
        fog=max(fog,veil);
    }
    finalColor=vec4(mix(rgb,mist,fog),alpha);
}"""
)


REAR = (
    """#version 330
"""
    + EROSION
    + """
in vec4 col;
in vec3 norm, pos;
uniform vec4 skySun, rearEye, climate;
out vec4 finalColor;
void main(){
    if(decay>0.) rotField();
    float day=skySun.w;
    vec3 light=mix(vec3(.224,.271,.363),vec3(.64,.663,.674)+
        vec3(.53,.44,.27)*max(0.,dot(normalize(norm),skySun.xyz)),day);
    vec3 rgb=col.rgb*light;
    if(round(col.a*255.)==245. && rearEye.w>.5)rgb=vec3(1.,.96,.75);
    vec3 fog=mix(vec3(.063,.096,.152),vec3(.923,.815,.659),day);
    rgb*=1.-climate.x*.25;
    fog=mix(fog,vec3(.56,.66,.75)*(.18+.82*day),climate.x);
    float d=length(pos-rearEye.xyz);
    finalColor=vec4(mix(rgb,fog,smoothstep(35.,278.-climate.y*135.,d)),1.);
}"""
)


# The same fixed batch is wrapped around the eye in world space. Depth testing
# keeps the streaks behind vehicles, buildings and terrain.
RAIN_VS = """#version 330
in vec3 vertexPosition, vertexNormal;
uniform mat4 mvp;
uniform vec4 rainEye, rainFlow, rainView, shelter, rainMotion;
out float strength;
void main(){
    vec3 speed=vec3(rainFlow.z,-12.-3.*vertexNormal.z,1.4);
    vec3 span=vec3(23.,12.,23.);
    vec3 travel=vec3(rainView.w,speed.yz*rainFlow.x);
    vec3 delta=mod(vertexPosition*span+travel-rainEye.xyz+.5*span,span)-.5*span;
    float d=length(delta);
    vec3 p=rainEye.xyz+delta;
    vec3 centre=p;
    p+=vertexNormal.y*(speed-rainMotion.xyz)*(.013+.007*vertexNormal.z);
    p.xz+=vertexNormal.x*rainView.xy*(.003+.0006*d);
    strength=(1.-smoothstep(7.,11.5,d))*smoothstep(rainView.z,rainView.z+.54,d);
    if(abs(centre.x)<18. && abs(centre.z)<13. && centre.y<6.7) strength=0.;
    if(abs(centre.x-shelter.x)<6.1 && abs(centre.z-shelter.y)<3.1 && centre.y<shelter.z) strength=0.;
    if(vertexNormal.z>rainFlow.y)strength=0.;
    p.z-=rainEye.w;
    gl_Position=mvp*vec4(p,1.);
}"""
RAIN_FS = """#version 330
in float strength;
uniform vec4 rainFlow;
out vec4 finalColor;
void main(){finalColor=vec4(.73,.843,.93,strength*(.20+.27*rainFlow.w));}
"""
