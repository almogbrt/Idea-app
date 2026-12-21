// Marketing & planning screen: scheduled publications synced from the
// IDEA content space. Only items that moved to scheduling appear here.
(function () {
  const list = document.getElementById("marketing-list");
  const empty = document.getElementById("marketing-empty");
  const meta = document.getElementById("marketing-meta");
  if (!list || !empty) return;
  function el(tag, cls, text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n;}
  async function load(){
    try{
      let r=await fetch("/api/v1/marketing-plan",{credentials:"include",cache:"no-store"});
      if(!r.ok) r=await fetch("/static/marketing-plan.json",{credentials:"include",cache:"no-store"});
      if(!r.ok) throw new Error(r.status);
      const data=await r.json();
      const today=new Date(); today.setHours(0,0,0,0);
      const items=(data.items||[]).filter(i=>i.status==="scheduled"&&new Date(i.date+"T00:00:00")>=today)
        .sort((a,b)=>(a.date+a.time).localeCompare(b.date+b.time));
      if(meta) meta.textContent=`${items.length} פרסומים מתוזמנים · סונכרן ${data.syncedAt} מ${data.source}`;
      list.replaceChildren(); empty.hidden=items.length>0;
      for(const i of items){
        const card=el("article","marketing-card");
        const when=new Date(i.date+"T"+i.time+":00").toLocaleString("he-IL",{weekday:"long",day:"numeric",month:"long",hour:"2-digit",minute:"2-digit"});
        card.append(el("div","marketing-when",when),el("h3","marketing-title",i.title),
          el("p","marketing-detail",`${i.format} · ${i.mediaCount} קבצי מדיה · ${i.targets}`),
          el("p","marketing-detail",i.autoPublish?"פרסום אוטומטי מופעל":"פרסום אוטומטי כבוי — יפורסם באישור"));
        if(i.note) card.append(el("p","marketing-note","⚠️ "+i.note));
        list.append(card);
      }
    }catch{ list.replaceChildren(); empty.hidden=false; empty.textContent="לא הצלחנו לטעון את לוח הפרסומים."; }
  }
  document.querySelectorAll('[data-nav="marketing"]').forEach(n=>n.addEventListener("click",load));
  load();
  setInterval(load,60000); // live sync: pick up schedule changes without reload
})();
