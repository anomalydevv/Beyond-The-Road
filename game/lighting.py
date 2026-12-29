"""Small forward renderer. All distances and falloff radii are in metres."""

VS = """#version 330
in vec3 vertexPosition;
in vec4 vertexColor;
in vec3 vertexNormal;
uniform mat4 mvp, matModel;
out vec4 col;
out vec3 pos, norm, local;
out vec2 panelUV;
void main(){
    gl_Position=mvp*vec4(vertexPosition,1);
    pos=(matModel*vec4(vertexPosition,1)).xyz;
    norm=mat3(matModel)*vertexNormal;
    local=vertexPosition;
    vec3 axis=abs(vertexNormal);
    panelUV=axis.y>.69?local.xz:(axis.x>axis.z?local.zy:local.xy);
    panelUV+=vec2(dot(vertexColor.rgb,vec3(12.1,16.,1.)),vertexColor.r*2.67);
    col=vertexColor;
}"""

DEPTH = """#version 330
in vec3 pos;
in vec4 col;
uniform vec4 centre, keyLight;
out vec4 finalColor;
void main(){
    float tag=round(col.a*255.);
    // The road receives shadows. Excluding its coplanar paint prevents self-shadowing.
    if(tag==248. || tag==249. || tag==236. || (keyLight.w>0.5 && pos.y>5.7)) discard;
    // Store linear depth in two colour channels of a regular render target.
    float z=clamp(.5-dot(pos-centre.xyz,keyLight.xyz)/128.,0.,1.);
    float high=floor(z*255.);
    finalColor=vec4(high/255., z*255.-high,0.,1.);
}"""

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
uniform vec4 screen, direction, skySun;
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
    finalColor=vec4(sky,1.);
}"""
)

FS = (
    """#version 330
#define WORLD
in vec4 col;
in vec3 pos, norm, local;
in vec2 panelUV;
out vec4 finalColor;
uniform vec4 eyeDay, sunFog, sunDir, carPose, carSize, lamps;
uniform vec4 beams[4], pairs[4], pitches;
uniform vec4 centre, keyLight, stopLight;
uniform sampler2D texture0, rearView;
uniform vec4 mirrors;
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
            q=vec2((local.x+.075)/.227,(local.y-mirrors.y)/.071)*vec2(.52,.63);
        }else{
            float s=sign(local.x);
            q=vec2((local.x-s*.196)/.169,(local.y-mirrors.z)/.092)*vec2(.35,.71);
            q.x+=.312*s;
        }
        vec3 rear=texture(rearView,vec2(.5-q.x,.5+q.y)).rgb;
        finalColor=vec4(rear*vec3(.845,.913,.963)+vec3(.038,.058,.064),1.);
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
        gloss=(1.-rust)*.335;
    }else if(tag==253.){
        vec2 p=abs(n.y)>.7?local.xz:vec2(abs(n.x)>.7?local.z:local.x,local.y);
        float vein=abs(noise(p*vec2(.24,.36)+noise(p*1.52)*.23+noise(p*6.)*.05)-.54);
        base-=.077*exp(-vein*61.)+.061*noise(p*.87);
        vec2 scale=p*.5;
        vec2 seam=abs(fract(scale+.5)-.5)/max(fwidth(scale),vec2(.0018));
        base*=.84+.16*smoothstep(.0,.86,min(seam.x,seam.y));
        gloss=.126;
    }else if(tag==251.){
        if(d<.22) { finalColor=vec4(0.); return; }
        gloss=.55;
        base=mix(vec3(.127,.275,.298),vec3(.395,.587,.642),.5+.5*refl.y);
        alpha=mix(.067,.324,smoothstep(.79,2.55,d))+.39*rim;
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
    vec3 env=mix(vec3(.198,.245,.361),vec3(.519,.591,.692),day)*(.878+.215*n.y);
    vec3 warm=mix(vec3(1.,.845,.613),vec3(1.,.46,.192),dusk);
    vec3 light=env+day*warm*direct*(1.-occ)*.803;
    float spec=pow(max(0.,dot(refl,sun)),48.)*day*(1.-occ);
    vec3 sky=mix(vec3(.475,.334,.233),vec3(.655,.826,1.),smoothstep(-.25,.37,refl.y))*(.16+.84*day);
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
        vec2 edge=abs(p)-carSize.xy;
        float shadow=1.-smoothstep(-.21,.51,max(edge.x,edge.y));
        vec2 gap=abs(p)-carSize.xy*vec2(.9,.63);
        float wheels=1.-smoothstep(.047,.34,length(gap*vec2(1.42,1.)));
        light*=1.-max(shadow*.49,wheels*.86);
        if(carSize.z>.0){
            float rear=length(vec2(abs(p.x)-carSize.x*.76,p.y-carSize.y-.41));
            light+=vec3(.728,.025,.005)*carSize.z*(1.-smoothstep(.0,1.23,rear));
        }
    }
    vec3 rgb=base*light;
    rgb=mix(rgb,sky,gloss*(.19+.78*rim)) + gloss*spec*vec3(.96,.964,.901);
    if(tag==252.)rgb=base*1.21;
    if(tag==250.)rgb=base;
    if(tag==243.)rgb=mix(vec3(.063,.132,.194),vec3(.82,.924,.954),day);
    if(tag==245. && lamps.x>.5)rgb=vec3(1.,.968,.772);
    if(tag==244.)rgb+=vec3(1.4,.135,.019)*lamps.y;
    if(tag==232. && lamps.z>.5)rgb=vec3(1.,.957,.821);
    // Soft shoulder on highlights keeps white marble and chrome distinct.
    rgb=min(rgb,.82)+.18*(1.-exp(-max(vec3(0.),rgb-.82)*5.555));
    float fog=smoothstep(sunFog.y*.119,sunFog.y*.965,d);
    finalColor=vec4(mix(rgb,horizon(day,dusk),fog),alpha);
}"""
)


REAR = """#version 330
in vec4 col;
in vec3 norm, pos;
uniform vec4 skySun, rearEye;
out vec4 finalColor;
void main(){
    float day=skySun.w;
    vec3 light=mix(vec3(.224,.271,.363),vec3(.64,.663,.674)+
        vec3(.53,.44,.27)*max(0.,dot(normalize(norm),skySun.xyz)),day);
    vec3 rgb=col.rgb*light;
    if(round(col.a*255.)==245. && rearEye.w>.5)rgb=vec3(1.,.96,.75);
    vec3 fog=mix(vec3(.063,.096,.152),vec3(.923,.815,.659),day);
    finalColor=vec4(mix(rgb,fog,smoothstep(35.,278.,length(pos-rearEye.xyz))),1.);
}"""
