// Exploratory geometry for the two static configurations shown in the reference poster.
// Not a trained or linguistically validated model. Unknown is always possible.
const sub=(a,b)=>[a.x-b.x,a.y-b.y,a.z-b.z];
const norm=v=>Math.hypot(...v); const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);
const dist=(a,b)=>norm(sub(a,b));
function angle(a,b,c){const u=sub(a,b),v=sub(c,b),n=norm(u)*norm(v);return n>1e-8?Math.acos(Math.max(-1,Math.min(1,dot(u,v)/n)))*180/Math.PI:0;}
export function starter(p){
 if(!Array.isArray(p)||p.length!==21||p.some(q=>!q||![q.x,q.y,q.z].every(Number.isFinite)))return null;
 const palm=dist(p[0],p[9]);if(palm<1e-5)return null;
 const fingers=[[5,6,7,8],[9,10,11,12],[13,14,15,16],[17,18,19,20]].map(([a,b,c,d])=>({bend:angle(p[a],p[b],p[c]),end:angle(p[b],p[c],p[d]),ratio:dist(p[a],p[d])/(dist(p[a],p[b])+dist(p[b],p[c])+dist(p[c],p[d])+1e-9)}));
 const curled=fingers.every(f=>f.ratio<.82&&(f.bend<150||f.end<150));
 // B can have a slightly bent little finger and imperfect depth estimates.
 const straight=fingers.filter(f=>f.ratio>=.83&&f.bend>=140&&f.end>=135).length>=3
    &&fingers.every(f=>f.ratio>=.76&&f.bend>=120&&f.end>=115);
 const thumb=dist(p[4],p[5])/palm, thumbAngle=angle(p[2],p[3],p[4]);
 // Thumb lateral extension separates A from a closed fist; B has fingers close and thumb across palm.
 const axis=sub(p[5],p[17]),thumbSide=sub(p[4],p[5]);const lateral=dot(axis,thumbSide)/(norm(axis)*palm+1e-9);
 const gaps=[dist(p[8],p[12]),dist(p[12],p[16]),dist(p[16],p[20])];
 const close=gaps.every(v=>v/palm<=.58)&&dist(p[8],p[20])<=1.55*dist(p[5],p[17]);
 const thumbNear=Math.min(...[5,9,13].map(i=>dist(p[4],p[i])))/palm;
 const thumbAcross=dist(p[4],p[9])/palm<=.92&&thumbNear<=.62&&lateral<=.22;
 if(curled&&thumb>.62&&thumbAngle>145&&lateral>.32)return 'A';
 if(straight&&close&&thumbAcross)return 'B';
 return null;
}
