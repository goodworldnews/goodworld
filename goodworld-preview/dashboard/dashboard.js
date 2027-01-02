"use strict";
(()=>{
const $=id=>document.getElementById(id);
const client=window.supabase?.createClient("https://jdmpmrhyjitmjyjuhtds.supabase.co","sb_publishable_Mi4xc0jwt_MFKhjKWZ1Vpw_bG6VPp3_");
const fmt=n=>n==null||!Number.isFinite(Number(n))?"—":Number(n).toLocaleString("ru-RU");
const date=s=>s?new Date(s).toLocaleString("ru-RU",{timeZone:"Europe/Vienna",day:"2-digit",month:"2-digit",hour:"2-digit",minute:"2-digit"}):"—";
const labels={"Medical Miracles":"Медицина","Animal Rescues":"Спасение животных","Human Kindness":"Доброта","Nature Returns":"Природа","Happy Endings":"Счастливые финалы","Breakthroughs for Good":"Открытия","Lucky Breaks":"Удачные случаи","AI for Good":"ИИ во благо","Technology for Good":"Технологии во благо","Incredible Achievements":"Невероятные достижения",needs_new_photo_query:"Нужен новый поиск фото",needs_photo_review:"Проверка фото",needs_photo_sync_or_review:"Синхронизация фото",needs_text_review:"Проверка текста",ready:"Готово",photo_search_pending:"Поиск фото"};
function node(tag,text,cls){const e=document.createElement(tag);if(text!=null)e.textContent=String(text);if(cls)e.className=cls;return e}
function line(parent,label,val,cls){let r=node("div",null,"line");r.append(node("span",label),node("span",val,cls));parent.append(r);return r}
function metric(label,value,sub){let e=node("div",null,"metric");e.append(node("small",label),node("div",value,"value"),node("small",sub));return e}
function ownerKpi(id,label,value,sub,cls){
 const e=metric(label,value,sub);e.id="owner-kpi-"+id;
 if(cls)e.classList.add(cls);
 const old=$(e.id);if(old)old.replaceWith(e);else (["google","social","youtube","cloudflare"].includes(id)?$("growthMetrics"):["published","reserve","newsletter","donations"].includes(id)?$("ownerOperations"):$("metrics")).append(e);
 return e;
}
function freshStamp(stamp,hours){
 const age=Date.now()-Date.parse(stamp||"");
 return Number.isFinite(age)&&age>=-60000&&age<=hours*3600000;
}
function kpiStamp(stamp,hours,source){
 return source+" · "+date(stamp)+(freshStamp(stamp,hours)?"":" · устарело");
}
function finishGrowthOverview(){for(const id of ["month","today","yesterday","weekavg","live","google","social","youtube","donations"]){const card=$("owner-kpi-"+id);if(!card)continue;const sub=card.querySelector("small:last-of-type");if(sub&&(sub.textContent.includes("загрузка")||sub.textContent==="GA4 · UTM social"||sub.textContent==="Видео за 30 дней")){sub.textContent="Отчёт недоступен или ещё не получен";card.classList.add("warn")}}}
function growthOverview(){
 for(const id of ["metrics","ownerOperations","growthMetrics"])$(id).replaceChildren();
 for(const [id,label,sub] of [["today","Посетители сегодня","GA4 · загрузка"],["yesterday","Посетители вчера","GA4 · загрузка"],["weekavg","В среднем / день · 7 д.","GA4 · загрузка"],["month","Посетители · 30 дней","GA4 · загрузка"],["live","Активны · 30 минут","GA4 · загрузка"],["published","Опубликовано сегодня","Редакция · загрузка"],["reserve","Готовый резерв","Редакция · загрузка"],["newsletter","Подписчики рассылки","Активные · загрузка"],["donations","Пожертвования","PayPal · загрузка"],["google","Клики из Google","Search Console · загрузка"],["social","Сессии из соцсетей · 30 д.","GA4 · UTM social"],["youtube","Просмотры Shorts","Видео за 30 дней"],["cloudflare","Cloudflare · визиты за 30 д.","Загрузка отчёта"]])ownerKpi(id,label,"—",sub);
 $("ownerDailyChart").replaceChildren(node("p","Загрузка…","muted"));$("ownerGoalValue").textContent="—";$("ownerGoalBar").replaceChildren();$("audienceStamp").textContent="GA4 · загрузка";
}
function selectOwnerTab(id){
 const panels=[...document.querySelectorAll("[data-owner-panel]")];if(!panels.some(p=>p.dataset.ownerPanel===id))return;
 for(const p of panels)p.hidden=p.dataset.ownerPanel!==id;
 for(const btn of document.querySelectorAll("[data-owner-tab]"))btn.setAttribute("aria-pressed",String(btn.dataset.ownerTab===id));
}
function initOwnerTabs(){for(const btn of document.querySelectorAll("[data-owner-tab]"))btn.addEventListener("click",()=>selectOwnerTab(btn.dataset.ownerTab));}
function gaCalendarDays(rows,today,days){
 const byDate=new Map((rows||[]).filter(r=>typeof r.date==="string"&&Number.isFinite(r.users)&&r.users>=0).map(r=>[r.date,r.users]));
 return Array.from({length:days},(_,i)=>{const key=new Date(Date.parse(today+"T12:00:00Z")-(days-1-i)*86400000).toISOString().slice(0,10);return {key,users:byDate.has(key)?byDate.get(key):null};});
}
function renderOwnerAudience(m,stamp,stale){
 const today=ownerDay(),dayStamp=new Intl.DateTimeFormat("en-CA",{timeZone:"Europe/Vienna",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date(stamp));
 const rows=gaCalendarDays(m.daily,today,14),last=rows[rows.length-1],prev=rows[rows.length-2],before=rows[rows.length-3];
 if(last.users==null&&dayStamp===today&&Number.isFinite(m.today?.users))last.users=m.today.users;
 const days=rows.slice(-8,-1),avg=days.every(x=>x.users!=null)?Math.round(days.reduce((n,x)=>n+x.users,0)/7):null;
 const change=prev.users!=null&&before.users>0?((prev.users/before.users-1)*100).toLocaleString("ru-RU",{maximumFractionDigits:1,signDisplay:"exceptZero"})+"% к предыдущему дню":"Последний полный день";
 ownerKpi("today","Посетители сегодня",fmt(last.users),last.users==null?"Отчёт ещё не получен":"Неполный день · "+date(stamp),stale?"warn":"");
 ownerKpi("yesterday","Посетители вчера",fmt(prev.users),change,stale?"warn":"");
 ownerKpi("weekavg","В среднем / день · 7 д.",fmt(avg),"7 завершённых дней",stale?"warn":"");
 $("audienceStamp").textContent=kpiStamp(stamp,.25,"GA4");
 const chart=$("ownerDailyChart");chart.replaceChildren();const peak=Math.max(1,...rows.map(x=>x.users??0));
 for(const x of rows){const c=node("div",null,"barcol"),b=node("div",null,"bar");if(x.key===today)b.classList.add("partial");if(x.users==null)b.classList.add("missing");b.style.height=(x.users==null?2:Math.max(2,x.users/peak*99))+"px";c.title=x.key+" · "+fmt(x.users)+(x.key===today?" (неполный день)":"");c.append(node("div",fmt(x.users)),b,node("div",x.key.slice(8)+"."+x.key.slice(5,7)));chart.append(c)}
 const month=m.month?.users;$("ownerGoalValue").textContent=fmt(month)+" / 1 000 000"+(Number.isFinite(month)?" · "+(month/1000000*100).toLocaleString("ru-RU",{maximumFractionDigits:5})+"%":"");$("ownerGoalBar").replaceChildren();if(Number.isFinite(month))bar($("ownerGoalBar"),month,1000000);
}
function bar(parent,n,total){let e=node("div",null,"progress"),s=node("span");s.style.width=Math.max(0,Math.min(100,total?n/total*100:0))+"%";e.append(s);parent.append(e)}
// Compact overview uses the same verified data as the expanded reports.
function overview(id,items){
 const el=$("overview-"+id);if(!el)return;
 el.replaceChildren();
 for(const [label,value,state] of items){
  const row=node("span",null,"overview-row");
  row.append(node("span",label,"overview-label"),node("span",value,"overview-number"+(state?" "+state:"")));
  el.append(row);
 }
}
function unavailable(id){overview(id,[["Данные","Недоступны","warn"]])}
function resetOverview(){for(const el of document.querySelectorAll(".overview-values"))el.replaceChildren(node("span","Загрузка…","muted"))}
let generation=0,timer=null;
function hide(message){if($("pressNetwork"))$("pressNetwork").replaceChildren();dispatcherSnapshot=null;dispatcherReport=null;dispatcherExpected=null;if($("dispatcher"))$("dispatcher").replaceChildren();for(const v of document.querySelectorAll(".video-preview video")){v.pause();v.removeAttribute("src");v.load()}if($("promotion"))$("promotion").replaceChildren();const la=$("languageAudience"),ls=$("languageSetup");if(la)la.replaceChildren();if(ls){ls.replaceChildren();delete ls.dataset.init}resetOverview();for(const d of document.querySelectorAll(".overview-section"))d.open=false;const pp=$("paypalsetup");if(pp){pp.replaceChildren();delete pp.dataset.init}if($("paypal"))$("paypal").replaceChildren();const gscBox=$("gscsetup");if(gscBox){gscBox.replaceChildren();delete gscBox.dataset.init}if($("gsc"))$("gsc").replaceChildren();const setup=$("ga4setup");if(setup){setup.replaceChildren();delete setup.dataset.init}if($("promotionsetup"))delete $("promotionsetup").dataset.init;if($("inspectionsetup"))delete $("inspectionsetup").dataset.init;generation++;clearInterval(timer);timer=null;$("dashboard").hidden=true;$("login").hidden=false;$("logout").hidden=true;for(const id of ["results","metrics","reserve","chart","publication","indexnow","translations","external","top","work","photoReview","runs","promotion","promotionsetup","inspection","inspectionsetup","browserAudit"])$(id)?.replaceChildren();$("updated").textContent="";$("status").hidden=true;$("loginStatus").textContent=message||""}

let dispatcherSnapshot=null,dispatcherReport=null,dispatcherExpected=null,dispatcherFilter="issues";
const dispatcherStatus={verified:["Результат подтверждён","ok"],observed:["Есть данные","muted"],attention:["Требует внимания","warn"],retry:["Нужен повтор","warn"],blocked:["Внешний блокер","warn"],waiting:["Ожидает данных","muted"],pending:["По расписанию позже","muted"],unknown:["Нет подтверждения","muted"]};
function dispatcherTable(parent,headers,rows,cls){
 const wrap=node("div",null,"scroll"),table=node("table",null,cls),thead=node("thead"),tr=node("tr"),body=node("tbody");
 for(const header of headers)tr.append(node("th",header));
 thead.append(tr);table.append(thead);
 for(const cells of rows){
  const row=node("tr");
  for(const cell of cells){
   const td=node("td");
   if(cell instanceof Node)td.append(cell);else td.textContent=cell==null?"—":String(cell);
   row.append(td);
  }
  body.append(row);
 }
 table.append(body);wrap.append(table);parent.append(wrap);
}
function dispatcherStatusNode(status){const s=dispatcherStatus[status]||["Неизвестно","muted"];return node("span",s[0],"tag "+s[1])}
function renderDispatcher(snapshot,report){
 const root=$("dispatcher");if(!root)return;
 root.replaceChildren();
 if(!snapshot||snapshot.mode!=="observe"||!Array.isArray(snapshot.tasks)){
  overview("dispatcher",[["Данные","Нет подтверждённого снимка","warn"]]);
  root.append(node("p",snapshot?.mode==="error"?"Серверный сборщик вернул ошибку. Остальные разделы работают отдельно.":"Снимок диспетчера пока недоступен.","warn"));
  return;
 }
 const ts=snapshot.tasks.map(t=>({...t}));
 if(report&&dispatcherExpected&&report.local_date===snapshot.local_day&&report.today_published===dispatcherExpected.today&&report.published_stories===dispatcherExpected.total&&Number.isFinite(report.target_languages)&&Number.isFinite(report.technically_complete_languages)&&Number.isFinite(report.missing_or_stale_translations)&&Number.isFinite(report.today_editorial_expected)&&Number.isFinite(report.today_editorial_complete)){
  const machine=ts.find(t=>t.process_id==="machine_translation"),editor=ts.find(t=>t.process_id==="editorial_translation");
  if(machine){machine.result+=" | Архив: "+fmt(report.technically_complete_languages)+"/"+fmt(report.target_languages)+" языков полностью; отсутствует/устарело "+fmt(report.missing_or_stale_translations);}
  if(editor){editor.result+=" | Архив: "+fmt(report.archive_editorial_complete)+"/"+fmt(report.archive_editorial_expected)+"; текущий опубликованный выпуск "+fmt(report.today_editorial_complete)+"/"+fmt(report.today_editorial_expected);}
 }
 const byId=new Map(ts.map(t=>[t.process_id,t]));
 const hasIssue=t=>["attention","retry","blocked","unknown"].includes(t.status);
 const confirmed=ts.filter(t=>t.status==="verified").length,issues=ts.filter(hasIssue).length,waiting=ts.length-confirmed-issues;
 const cron=Array.isArray(snapshot.cron)?snapshot.cron:[],failures=cron.reduce((n,x)=>n+Number(x.failed||0),0),runs=cron.reduce((n,x)=>n+Number(x.runs||0),0);
 overview("dispatcher",[["Подтверждён результат",fmt(confirmed)+" / "+fmt(ts.length),"ok"],["Требуют проверки",fmt(issues),issues?"warn":"ok"],["Ошибок cron",fmt(failures),failures?"error":"ok"]]);
 root.append(node("p","Поиск подключён к диспетчеру; остальные процессы поэтапно переводятся под его управление. Данные базы: "+date(snapshot.observed_at)+". Зависимости показывают проектируемый порядок, а не фактическую блокировку действующих задач.","muted"));
 if(Date.now()-Date.parse(snapshot.observed_at)>=15*60000)root.append(node("p","Снимок старше 15 минут. Не считайте статусы актуальными.","warn"));
 const cards=node("div",null,"dispatcher-counts");
 for(const x of [["Подтверждено",confirmed,"ok"],["Требует проверки",issues,"warn"],["Ожидание / наблюдение",waiting,"muted"],["Запусков cron сегодня",runs,"muted"]]){
  const el=node("div",null,"metric");
  el.append(node("small",x[0]),node("div",fmt(x[1]),"value "+x[2]));
  cards.append(el);
 }
 root.append(cards);
 const controls=node("div",null,"toolbar"),label=node("label","Показывать: "),select=node("select");
 select.setAttribute("aria-label","Фильтр процессов");
 for(const x of [["issues","Требуют проверки"],["all","Все процессы"],["waiting","Ожидают / наблюдение"],["verified","Подтверждён результат"]]){
  const opt=node("option",x[1]);opt.value=x[0];select.append(opt);
 }
 select.value=dispatcherFilter;
 select.addEventListener("change",()=>{dispatcherFilter=select.value;renderDispatcher(dispatcherSnapshot,dispatcherReport)});
 label.append(select);controls.append(label);root.append(controls);
 const shown=ts.filter(t=>dispatcherFilter==="all"||(dispatcherFilter==="issues"&&hasIssue(t))||(dispatcherFilter==="verified"&&t.status==="verified")||(dispatcherFilter==="waiting"&&!hasIssue(t)&&t.status!=="verified"));
 const taskRows=[];
 for(const t of shown){
  const name=node("div",null,"dispatcher-task");name.append(node("strong",t.label),node("small",t.stage,"muted"));
  const state=node("div");state.append(dispatcherStatusNode(t.status));
  const dependencies=(t.depends||[]).map(id=>byId.get(id)).filter(Boolean);
  if(dependencies.length){
   const unready=dependencies.filter(x=>!["verified","observed"].includes(x.status));
   state.append(node("small",t.process_id==="text"&&t.gate==="ready"&&unready.length?"Можно обработать накопленную очередь":unready.length?"Ждёт по проекту: "+unready.map(x=>x.label).join(", "):"Зависимости подтверждены","dispatcher-deps "+(unready.length&&!(t.process_id==="text"&&t.gate==="ready")?"warn":"muted")));
  }
  const result=node("div");result.append(node("span",t.result||"—"),node("small",t.last_at?"Последние данные: "+date(t.last_at):"Время результата не подтверждено","muted"));
  taskRows.push([name,t.schedule,state,result]);
 }
 if(taskRows.length)dispatcherTable(root,["Процесс","Текущее расписание","Результат / зависимость","Фактические данные"],taskRows,"dispatcher-table");
 else root.append(node("p","Нет процессов по выбранному фильтру.","muted"));
 const tech=node("details",null,"dispatcher-details");
 tech.append(node("summary","Серверные запуски · "+fmt(cron.length)+" задач · "+fmt(runs)+" запусков · "+fmt(failures)+" ошибок"));
 tech.append(node("p","Cron в UTC. Для HTTP-задач время означает отправку запроса, не завершение работы. Успешный запуск не доказывает полезный результат.","muted"));
 const cronRows=[];
 for(const x of cron){
  const duration=x.avg_seconds==null?"—":String(x.avg_seconds)+" сек."+(x.timing_kind==="request_only"?" (HTTP)":"");
  cronRows.push([x.name,x.utc_schedule,fmt(x.runs),node("span",fmt(x.failed),x.failed?"error":"muted"),x.last_start?date(x.last_start):"—",duration]);
 }
 dispatcherTable(tech,["Задача","Cron (UTC)","Сегодня","Ошибок","Последний запуск","Среднее время"],cronRows,"dispatcher-cron");root.append(tech);

 const editorial=node("details",null,"dispatcher-details");
 editorial.append(node("summary","Редакционные решения · последние 30"));
 editorial.append(node("p","Принят текст ≠ готова новость. Фото и право публикации проверяются отдельно. Отложенные источники возвращаются в очередь только после срока повтора.","muted"));
 const decisionLabels={accepted_text:"Текст принят",reject_metadata:"Отклонено по метаданным",reject_verified:"Отклонено после проверки",deferred_source:"Отложено"};
 const decisionRows=[];
 for(const x of (snapshot.editorial_decisions||[])){
  const state=node("span",decisionLabels[x.decision]||x.decision,"tag "+(x.decision==="accepted_text"?"ok":x.decision==="deferred_source"?"warn":"muted"));
  const article=node("div");article.append(node("strong",x.title),node("small",x.category,"muted"));
  const reason=node("div");reason.append(node("span",x.reason||"Нет записанной причины"));
  if(x.retry_at)reason.append(node("small","Повтор не ранее: "+date(x.retry_at),"muted"));
  decisionRows.push([date(x.decided_at),article,state,reason]);
 }
 if(decisionRows.length)dispatcherTable(editorial,["Время","Сюжет","Решение","Причина / повтор"],decisionRows,"dispatcher-history");
 else editorial.append(node("p","Редакционных решений пока нет.","muted"));
 root.append(editorial);
 const history=node("details",null,"dispatcher-details");
 history.append(node("summary","История изменения статусов · последние 50 событий"));
 history.append(node("p","История начата с момента подключения диспетчера, хранится 30 дней. Внешний отчёт переводов пока отображается отдельно, без записи в серверную историю.","muted"));
 const histRows=[];
 for(const x of (snapshot.events||[]))histRows.push([date(x.recorded_at),byId.get(x.process_id)?.label||x.process_id,dispatcherStatusNode(x.status),x.summary]);
 dispatcherTable(history,["Время","Процесс","Статус","Результат"],histRows,"dispatcher-history");root.append(history);
}


function renderResults(m,stamp){
 const root=$("results");root.replaceChildren();
 const o=m.outcomes,r=m.reserve_health||{},machine=m.edition_machine||{},review=m.edition_review||{},w=m.operations_watchdog||{};
 root.append(node("h2","Результаты дня · "+(o?.day||"")));
 if(!o){root.append(node("p","Нажмите «Обновить», чтобы получить новые показатели из базы.","muted"));return}
 const net=Number.isFinite(o.new_ready_observed)&&Number.isFinite(o.published_today)?o.new_ready_observed-o.published_today:null, goal=r.daily_replenishment_target??null;
 const cards=node("div",null,"result-grid");
 cards.append(metric("Опубликовано",fmt(o.published_today)+" / 10","Сегодня"),metric("Новых готовых · учтено",fmt(o.new_ready_observed)+" / "+goal,"Цель пополнения"),metric("Резерв по квотам",fmt(r.balanced)+" / "+fmt(r.target),fmt(r.covered_full_days)+" полных выпусков"),metric("Баланс пополнения",(net>0?"+":"")+fmt(net),"Учтено новых минус опубликовано"),metric("Машинные переводы",fmt(machine.ready)+" / "+fmt(machine.expected),"Выпуск "+(o.target_edition||"")),metric("Вычитка выпуска",fmt(review.ready)+" / "+fmt(review.expected),fmt(o.reviews_saved_today)+" сохранено за день"),metric("YouTube Shorts",fmt(o.social.youtube)+" / 5","Подтверждённые публикации"),metric("Instagram",fmt(o.social.instagram_cards)+" / 2 · "+fmt(o.social.instagram_reels)+" / 1","Карточки · Reel"));
 root.append(cards);
 const issues=node("div",null,"result-issues");issues.append(node("h2","Редакционные показатели · контроль"));
 const alerts=[];
 if(r.shortage>0)alerts.push(["Резерв: не хватает "+fmt(r.shortage)+" новостей по квотам.","warn"]);
 if(machine.ready<machine.expected)alerts.push(["Не хватает машинных переводов: "+fmt(machine.expected-machine.ready)+".","warn"]);
 if(review.ready<review.expected)alerts.push(["Не вычитано: "+fmt(review.expected-review.ready)+" переводов ближайшего выпуска.","warn"]);
 if(o.social.pending_claims>0)alerts.push(["Не подтверждены внешние публикации: "+fmt(o.social.pending_claims)+". Не отправлять повторно.","error"]);
 if(o.contact_pending>0)alerts.push(["Контактные сообщения ожидают подтверждения доставки: "+fmt(o.contact_pending)+".","warn"]);
 if(w.critical>0)alerts.push(["Watchdog: "+fmt(w.critical)+" предупреждений в снимке "+date(w.checked_at)+". Не текущая проверка; см. журнал.","warn"]);
 if(!freshStamp(stamp,3.5))alerts.push(["Снимок редакции старше 3,5 часов. Для актуального состояния пересчитайте редакцию.","warn"]);if(!alerts.length)alerts.push(["В последнем снимке проблем не обнаружено.","ok"]);
 for(const [t,cls] of alerts)issues.append(node("p",t,cls));
 root.append(issues);
 const details=node("div",null,"result-detail"),ed=node("section",null,"panel"),ph=node("section",null,"panel");
 ed.append(node("h2","Производительность редакции"));line(ed,"Новые кандидаты RSS",fmt(o.discovery.candidates));line(ed,"Принятые тексты (журнал)",fmt(o.accepted_texts));line(ed,"Источников проверено RSS",fmt(o.discovery.feeds));line(ed,"Ошибки RSS",fmt(o.discovery.errors));line(ed,"Вычитка сегодняшнего выпуска при публикации",fmt(o.published_review_count)+" / "+fmt(o.published_translation_count));
 ph.append(node("h2","Фотографии и доставка"));line(ph,"Одобрено / отклонено",fmt(o.photos.approved)+" / "+fmt(o.photos.rejected));line(ph,"Архивировано",fmt(o.photos.stored));line(ph,"Ожидают архивации",fmt(o.photos.awaiting_archive));line(ph,"Сообщения без подтверждения доставки",fmt(o.contact_pending));
 details.append(ed,ph);const technical=node("details",null,"result-history");technical.append(node("summary","Подробности работы редакции"),details);root.append(technical);
 const history=node("details",null,"result-history");history.append(node("summary","Результаты за 7 дней"));
 dispatcherTable(history,["Дата","Новых готовых (учёт)","Опубликовано","Баланс","Вычитано"],(o.history||[]).map(x=>[x.day,fmt(x.new_ready_observed),fmt(x.published),fmt(x.new_ready_observed-x.published),fmt(x.reviews_saved)]));
 root.append(history,node("p","Готовые новости учитываются при фиксации резерва. Цель пополнения берётся из серверного снимка резерва. Переводы считаются вычитанными только после сохранения редакторского решения. Снимок: "+date(stamp)+".","result-note"));
}

function render(row){const m=row.metrics||{},core=m.reserve||[],expansion=m.expansion_reserve||[],transition=m.edition_transition||{},r=[...core,...expansion],sum=r.reduce((s,x)=>s+Number(x.ready||0),0),balanced=r.reduce((s,x)=>s+Math.min(Number(x.ready||0),Number(x.target||0)),0),target=r.reduce((s,x)=>s+Number(x.target||0),0);
dispatcherSnapshot=m.dispatcher||null;dispatcherReport=null;dispatcherExpected={today:Number(m.published_today),total:Number(m.published_total)};renderDispatcher(dispatcherSnapshot);
renderResults(m,row.updated_at);$("updated").textContent="Редакция: "+date(row.updated_at)+" · Вена"+(freshStamp(row.updated_at,3.5)?"":" · снимок старше 3,5 часов")+" · у каждого источника своё время обновления";$("status").hidden=true;$("status").textContent="";
growthOverview();
 const current=m.outcomes?.day===ownerDay(),targetDaily=transition.active_daily_target??10;
 ownerKpi("published","Опубликовано сегодня",current?fmt(m.published_today)+" / "+fmt(targetDaily):"—",kpiStamp(row.updated_at,3.5,"Редакция"),current&&m.published_today>=targetDaily?"ok":"");
 const reserveN=transition.total_ready??balanced,reserveTarget=transition.active_reserve_target??target;
 const reserveCard=ownerKpi("reserve","Готовый резерв",fmt(reserveN)+" / "+fmt(reserveTarget),fmt(transition.full_days_all_topics)+" полных выпусков · "+date(row.updated_at),!freshStamp(row.updated_at,3.5)?"warn":"");bar(reserveCard,reserveN,reserveTarget);
 ownerKpi("newsletter","Подписчики рассылки",fmt(m.newsletter_active),kpiStamp(row.updated_at,3.5,"Активные"),!freshStamp(row.updated_at,3.5)?"warn":"");
overview("reserve",[["Готово по квотам",fmt(balanced)+" / "+fmt(target),balanced>=target&&target>0?"ok":"warn"],["Дней в резерве",fmt(m.full_days)],["Все 10 категорий · дней",fmt(transition.full_days_all_topics)]]);
let e=$("reserve");e.replaceChildren();e.append(node("h2","Основные категории"));for(const x of core){line(e,labels[x.category]||x.category,fmt(x.ready)+" / "+fmt(x.target),x.ready>=x.target?"ok":"warn");bar(e,x.ready,x.target)}if(expansion.length){e.append(node("h2","Дополнительные категории"));for(const x of expansion){line(e,labels[x.category]||x.category,fmt(x.ready)+" / "+fmt(x.target),x.ready>=x.target?"ok":"warn");bar(e,x.ready,x.target)}line(e,"До целевого резерва",fmt(transition.remaining_slots));line(e,"Полных дней по 10 категориям",fmt(transition.full_days_all_topics));e.append(node("p",transition.active_daily_target===10?(transition.remaining_slots===0?"Выпуск 10 новостей активирован, резерв полностью заполнен.":"Выпуск 10 новостей активирован, продолжается пополнение резерва."): "Подготовка к расширению выпуска.","muted"));}
e=$("chart");e.replaceChildren();for(const x of m.daily||[]){const c=node("div",null,"barcol"),b=node("div",null,"bar");b.style.height=Math.max(2,Math.min(100,Number(x.n)*12))+"px";c.append(node("div",x.n),b,node("div",String(x.pub_date).slice(5)));e.append(c)}
const p=m.publication_check||{};
overview("publication",[["Сегодня",fmt(m.published_today)+" / "+fmt(transition.active_daily_target??m.reserve_health?.categories?.length)],["Всего в архиве",fmt(m.published_total)],["Контроль",p.status||"—"]]);
overview("indexnow",[["HTTP",m.indexnow?.last_status??"—",m.indexnow?.last_status===200?"ok":"warn"],["Пакет URL",fmt(m.indexnow?.last_submitted_count)],["Отправка",date(m.indexnow?.last_success_at)]]);
overview("top",[["Лайки всего",fmt(m.likes)],["В рейтинге",fmt(m.top_stories?.length)],["Лидер",m.top_stories?.[0]?fmt(m.top_stories[0].likes)+" ♥":"—"]]);
overview("work",[["На проверке текста",fmt((m.work||[]).find(x=>x.stage==="needs_text_review")?.n)],["На проверке фото",fmt((m.work||[]).find(x=>x.stage==="needs_photo_review")?.n)],["Задания фото",m.photo_jobs?.length?fmt(m.photo_jobs.reduce((a,x)=>a+Number(x.n||0),0)):"—"]]);
const lastRun=m.editorial_runs?.[0];overview("runs",[["Последний запуск",date(lastRun?.started_at)],["Статус",lastRun?.outcome||"—"],["Готово за запуск",fmt(lastRun?.new_ready)]]);
$("publication").textContent="Последняя проверка: "+(p.status||"—")+" · "+date(p.checked_at);
e=$("indexnow");e.replaceChildren();line(e,"HTTP статус",m.indexnow?.last_status??"—",m.indexnow?.last_status===200?"ok":"warn");line(e,"Последняя успешная отправка",date(m.indexnow?.last_success_at));line(e,"Последний пакет URL",fmt(m.indexnow?.last_submitted_count));
e=$("external");e.replaceChildren();for(const k of ["Страны аудитории","Просмотры","Репосты","Пожертвования PayPal / крипто","Расходы проекта"])line(e,k,"—");
e=$("top");e.replaceChildren();if(!m.top_stories?.length)e.append(node("p","Пока нет лайков.","muted"));for(const s of m.top_stories||[]){const r=node("div",null,"line"),a=node("a",s.title);a.href="/read.html?story="+encodeURIComponent(s.slug);r.append(a,node("span",fmt(s.likes)+" ♥"));e.append(r)}
e=$("work");e.replaceChildren();for(const x of m.work||[])line(e,labels[x.stage]||x.stage,fmt(x.n));e.append(node("h2","Задания поиска фото"));for(const x of m.photo_jobs||[])line(e,x.status,fmt(x.n));
try{renderPhotoReview(m)}catch{const root=$("photoReview");if(root){root.replaceChildren(node("p","Раздел проверки фотографий временно недоступен. Остальные данные кабинета доступны.","warn"));delete root.dataset.signature;}}
e=$("runs");e.replaceChildren();for(const x of m.editorial_runs||[]){const tr=node("tr");for(const v of [date(x.started_at),x.outcome,fmt(x.new_text),fmt(x.new_ready),x.blocker||"—"])tr.append(node("td",v));e.append(tr)}
}
async function translations(g){try{const res=await fetch("/translation-health.json",{cache:"no-store"});if(!res.ok)throw Error();const t=await res.json();if(g!==generation)return;dispatcherReport=t;renderDispatcher(dispatcherSnapshot,dispatcherReport);overview("translations",[["Языки",fmt(t.technically_complete_languages)+" / "+fmt(t.target_languages)],["Нет / устарели",fmt(t.missing_or_stale_translations),t.missing_or_stale_translations>0?"warn":"ok"],["Редактура сегодня",fmt(t.today_editorial_complete)+" / "+fmt(t.today_editorial_expected)]]);const e=$("translations");e.replaceChildren();line(e,"Языки с полным покрытием",fmt(t.technically_complete_languages)+" / "+fmt(t.target_languages));bar(e,t.technically_complete_languages,t.target_languages);line(e,"Отсутствующие / устаревшие",fmt(t.missing_or_stale_translations));line(e,"Редактура сегодня",fmt(t.today_editorial_complete)+" / "+fmt(t.today_editorial_expected));bar(e,t.today_editorial_complete,t.today_editorial_expected);if(Number.isFinite(t.archive_editorial_expected)){line(e,"Редактура всего архива",fmt(t.archive_editorial_complete)+" / "+fmt(t.archive_editorial_expected));bar(e,t.archive_editorial_complete,t.archive_editorial_expected);line(e,"Переводы с диагностическими флагами",fmt(t.quality_flagged_pairs),t.quality_flagged_pairs?"warn":"ok");e.append(node("p","Флаги требуют проверки, но не означают автоматически ошибку. Отсутствие флага не гарантирует смысловую точность.","muted"));}e.append(node("p","Обновлено: "+date(t.checked_at)+" · машинные переводы не гарантируют редакционное качество.","muted"))}catch{if(g===generation){$("translations").textContent="Отчёт недоступен";unavailable("translations")}}}

const GW_GA_SCRIPT="// GoodWorld GA4 sync. Private Google Apps Script only.\nconst GW_PROPERTY = 'properties/561555821';\nconst GW_ENDPOINT = 'https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-ga4-sync';\nconst GW_TOKEN = '__TOKEN__';\nfunction install() {\n  syncGoodWorldGA4();\n  ScriptApp.getProjectTriggers().filter(t=>t.getHandlerFunction()==='syncGoodWorldGA4').forEach(t=>ScriptApp.deleteTrigger(t));\n  ScriptApp.newTrigger('syncGoodWorldGA4').timeBased().everyMinutes(5).create();\n}\nfunction syncGoodWorldGA4() {\n  const lock=LockService.getScriptLock(); if(!lock.tryLock(1000))return;\n  try {\n    const metrics=['totalUsers','activeUsers','sessions','screenPageViews'];\n    const names=['users','active_users','sessions','views'];\n    const values=r=>Object.fromEntries(names.map((k,i)=>[k,Number(r?.metricValues?.[i]?.value||0)]));\n    const query=(start,end,dimensions=[],metricNames=metrics,extra={})=>AnalyticsData.Properties.runReport({\n      dateRanges:[{startDate:start,endDate:end}],metrics:metricNames.map(name=>({name})),\n      dimensions:dimensions.map(name=>({name})),...extra\n    },GW_PROPERTY);\n    const props=PropertiesService.getScriptProperties();\n    let core;\n    try{core=JSON.parse(props.getProperty('GW_CORE')||'null')}catch(e){}\n    const now=Date.now();\n    // Refresh realtime every five minutes; refresh core reports every 30 minutes.\n    if(!core||now-core.at>=30*60*1000||new Date(core.at).getUTCDate()!==new Date(now).getUTCDate()){\n      const today=query('today','today');\n      const month=query('29daysAgo','today');\n      const daily=query('13daysAgo','today',['date'],metrics,{orderBys:[{dimension:{dimensionName:'date'}}]});\n      const geo=query('29daysAgo','today',['country'],['activeUsers'],{limit:20,orderBys:[{metric:{metricName:'activeUsers'},desc:true}]});\n      const share=query('6daysAgo','today',[],['eventCount'],{dimensionFilter:{filter:{fieldName:'eventName',stringFilter:{matchType:'EXACT',value:'share'}}}});\n      core={at:now,today:values(today.rows?.[0]),month:values(month.rows?.[0]),\n        daily:(daily.rows||[]).map(r=>({date:r.dimensionValues[0].value.replace(/^(....)(..)(..)$/,'$1-$2-$3'),...values(r)})),\n        countries:(geo.rows||[]).map(r=>({country:r.dimensionValues[0].value,active_users:Number(r.metricValues[0].value)})),\n        shares:Number(share.rows?.[0]?.metricValues?.[0]?.value||0)};\n      props.setProperty('GW_CORE',JSON.stringify(core));\n    }\n    const live=AnalyticsData.Properties.runRealtimeReport({metrics:[{name:'activeUsers'}]},GW_PROPERTY);\n    const response=UrlFetchApp.fetch(GW_ENDPOINT,{method:'post',contentType:'application/json',headers:{'x-gw-sync-token':GW_TOKEN},payload:JSON.stringify({property_id:'561555821',realtime_users:Number(live.rows?.[0]?.metricValues?.[0]?.value||0),...core}),muteHttpExceptions:true});\n    if(response.getResponseCode()!==200)throw Error('GoodWorld sync rejected: '+response.getResponseCode());\n    console.log('GoodWorld GA4 sync OK');\n  } finally {lock.releaseLock()}\n}";
let pairingBusy=false;
function ga4Setup(row){
 let e=$("ga4setup");if(!e||e.dataset.init==="yes")return;
 e.dataset.init="yes";
 const note=node("p",row.ingest_token_hash?"Ключ уже создан. Новый ключ заменит предыдущий.":"Для подключения GA4 создайте защищённый ключ и установите скрипт Google.","muted");
 const btn=node("button",row.ingest_token_hash?"Заменить ключ и получить скрипт":"Получить скрипт для GA4");btn.type="button";
 const result=node("div");e.replaceChildren(note,btn,result);
 btn.onclick=async()=>{
  if(pairingBusy)return;
  if(row.ingest_token_hash&&!confirm("Заменить ключ? Предыдущий скрипт перестанет синхронизировать данные."))return;
  pairingBusy=true;btn.disabled=true;result.replaceChildren();
  try{
   const token=Array.from(crypto.getRandomValues(new Uint8Array(32)),b=>b.toString(16).padStart(2,"0")).join("");
   const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(token))),b=>b.toString(16).padStart(2,"0")).join("");
   const {data:sessionData}=await client.auth.getSession();if(!sessionData?.session)throw Error();
   const {data,error}=await client.from("goodworld_ga4_dashboard").update({ingest_token_hash:hash}).eq("owner_id",sessionData.session.user.id).select("owner_id").single();
   if(error||!data)throw Error();
   row.ingest_token_hash=hash;btn.textContent="Заменить ключ и получить скрипт";
   const ta=node("textarea");ta.value=GW_GA_SCRIPT.replace("__TOKEN__",token);ta.readOnly=true;ta.rows=8;ta.style.cssText="width:100%;margin:12px 0;background:#101827;color:#eff4fa;border:1px solid #2b384c;border-radius:8px;padding:10px;font:12px monospace";
   const copy=node("button","Скопировать весь скрипт");copy.type="button";copy.onclick=async()=>{try{await navigator.clipboard.writeText(ta.value);copy.textContent="Скопировано"}catch{ta.select()}};
   const a=node("a","Открыть Google Apps Script");a.href="https://script.google.com/";a.target="_blank";a.rel="noopener noreferrer";
   result.append(node("p","Скопируйте скрипт в новый частный проект Google Apps Script, добавьте сервис Google Analytics Data API, затем запустите install и разрешите доступ. Не публикуйте этот скрипт и не передавайте ключ.","muted"),ta,copy,node("p"),a);
  }catch{result.textContent="Не удалось создать ключ. Проверьте авторизацию."}finally{pairingBusy=false;btn.disabled=false}
 };
}
async function ga4(g){
 try{
  const {data,error}=await client.from("goodworld_ga4_dashboard").select("updated_at,metrics,ingest_token_hash").maybeSingle();
  if(g!==generation)return;if(error||!data)throw Error();
  ga4Setup(data);
  const m=data.metrics||{},e=$("external");
  if(!data.updated_at||!m.today){unavailable("audience");e.replaceChildren(node("p","GA4: ожидается первая синхронизация.","muted"));line(e,"Расходы","—");return}
  const stale=Date.now()-Date.parse(data.updated_at)>15*60000;
  overview("audience",[["Посетители сегодня",fmt(m.today.users)],["За 30 дней",fmt(m.month?.users)],["Активные за 30 мин",fmt(m.realtime_users),stale?"warn":"ok"]]);
  const month=m.month?.users;
  ownerKpi("month","Читатели · 30 дней",fmt(month),kpiStamp(data.updated_at,.25,"GA4 · согласие"),stale?"warn":"");
  renderOwnerAudience(m,data.updated_at,stale);
   ownerKpi("live","Активны · 30 минут",fmt(m.realtime_users),kpiStamp(data.updated_at,.25,"GA4 Realtime"),stale?"warn":"");
  e.replaceChildren();
  line(e,"Уникальные посетители за 30 дней",fmt(m.month?.users));
  bar(e,m.month?.users,1000000);
  line(e,"Сессии сегодня",fmt(m.today.sessions));
  line(e,"Просмотры сегодня",fmt(m.today.views));
  line(e,"Просмотры за 30 дней",fmt(m.month?.views));
  line(e,"События Share за 7 дней",fmt(m.shares));
  e.append(node("h2","География за 30 дней"));for(const c of m.countries||[])line(e,c.country,fmt(c.active_users));
  e.append(node("h2","Посетители по дням"));
  const ch=node("div",null,"chart"),peak=Math.max(1,...(m.daily||[]).map(x=>x.users));
  for(const x of m.daily||[]){const c=node("div",null,"barcol"),b=node("div",null,"bar");b.style.height=Math.max(2,x.users/peak*100)+"px";c.append(node("div",fmt(x.users)),b,node("div",x.date.slice(5)));ch.append(c)}e.append(ch);
  line(e,"Расходы","—");
  e.append(node("p","GA4: "+date(data.updated_at)+(stale?" · данные устарели":"")+" · учитывается аналитика с согласием, включая тестовые визиты. Исторические отчёты GA4 могут обновляться с задержкой.","muted"));
 }catch{if(g===generation){$("external").textContent="GA4: не удалось получить данные.";unavailable("audience")}}
}


const GW_GSC_SCRIPT="// GoodWorld Search Console: append to existing GA4 Code.gs; uses existing GW_TOKEN.\nfunction installSearchConsole() {\n  syncGoodWorldSearchConsole();\n  ScriptApp.getProjectTriggers().filter(t=>t.getHandlerFunction()==='syncGoodWorldSearchConsole').forEach(t=>ScriptApp.deleteTrigger(t));\n  ScriptApp.newTrigger('syncGoodWorldSearchConsole').timeBased().everyDays(1).atHour(12).create();\n}\nfunction syncGoodWorldSearchConsole() {\n  const site='sc-domain:goodworld.news';\n  const dateAgo=n=>Utilities.formatDate(new Date(Date.now()-n*86400000),'America/Los_Angeles','yyyy-MM-dd');\n  const start=dateAgo(30),end=dateAgo(3);\n  const api='https://www.googleapis.com/webmasters/v3/sites/'+encodeURIComponent(site)+'/searchAnalytics/query';\n  function query(dimensions,limit) {\n    const response=UrlFetchApp.fetch(api,{method:'post',contentType:'application/json',\n      headers:{Authorization:'Bearer '+ScriptApp.getOAuthToken()},\n      payload:JSON.stringify({startDate:start,endDate:end,type:'web',dataState:'final',dimensions,rowLimit:limit}),\n      muteHttpExceptions:true});\n    if(response.getResponseCode()!==200)throw Error('Search Console API '+response.getResponseCode()+': '+response.getContentText().slice(0,800));\n    return JSON.parse(response.getContentText()).rows||[];\n  }\n  const metrics=r=>({clicks:Number(r?.clicks||0),impressions:Number(r?.impressions||0),ctr:Number(r?.ctr||0),position:Number(r?.position||0)});\n  const total=metrics(query([],1)[0]);\n  const rows=(dimension,key,limit)=>query([dimension],limit).map(r=>({[key]:r.keys[0],...metrics(r)}));\n  const payload={site,start,end,total,daily:rows('date','date',28),queries:rows('query','query',20),pages:rows('page','page',20)};\n  const response=UrlFetchApp.fetch('https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-gsc-sync',{\n    method:'post',contentType:'application/json',headers:{'x-gw-sync-token':GW_TOKEN},payload:JSON.stringify(payload),muteHttpExceptions:true});\n  if(response.getResponseCode()!==200)throw Error('GoodWorld Search Console sync rejected: '+response.getResponseCode());\n  console.log('GoodWorld Search Console sync OK');\n}";
function gscSetup(){
 const e=$("gscsetup");if(!e||e.dataset.init==="yes")return;e.dataset.init="yes";
 const details=node("details"),summary=node("summary","Подключить Google Search Console");details.append(summary);
 details.append(node("p","Дополните существующий GoodWorld Analytics в Apps Script кодом ниже. Сохраните имеющийся GA4 код и GW_TOKEN. Для API потребуется разрешение webmasters.readonly в манифесте и включённый Search Console API в Google Cloud, если он ещё не включён.","muted"));
 const ta=node("textarea");ta.value=GW_GSC_SCRIPT;ta.readOnly=true;ta.rows=8;ta.style.cssText="width:100%;margin:12px 0;background:#101827;color:#eff4fa;border:1px solid #2b384c;border-radius:8px;padding:10px;font:12px monospace";
 const btn=node("button","Скопировать дополнение");btn.type="button";btn.onclick=async()=>{try{await navigator.clipboard.writeText(ta.value);btn.textContent="Скопировано"}catch{ta.select()}};
 details.append(ta,btn);e.replaceChildren(details);
}
async function gsc(g){
 try{
 const {data,error}=await client.from("goodworld_gsc_dashboard").select("updated_at,metrics").maybeSingle();
 if(g!==generation)return;if(error||!data)throw Error();gscSetup();
 const e=$("gsc"),m=data.metrics||{};e.replaceChildren();
 if(!data.updated_at||!m.total){unavailable("gsc");e.append(node("p","Ожидается первая синхронизация Search Console.","muted"));return}
 const stale=Date.now()-Date.parse(data.updated_at)>36*3600000;
 const t=m.total;ownerKpi("google","Клики из Google",fmt(t.clicks),(m.start||"")+" — "+(m.end||"")+" · "+kpiStamp(data.updated_at,36,"GSC"),stale?"warn":"");overview("gsc",[["Показы",fmt(t.impressions)],["Клики",fmt(t.clicks)],["CTR",t.ctr==null?"—":(t.ctr*100).toLocaleString("ru-RU",{maximumFractionDigits:2})+"%",stale?"warn":""]]);e.append(node("p",m.start+" – "+m.end+" · Google Web Search","muted"));
 line(e,"Показы",fmt(t.impressions));line(e,"Клики",fmt(t.clicks));line(e,"CTR",(t.ctr*100).toLocaleString("ru-RU",{maximumFractionDigits:2})+"%");line(e,"Средняя позиция",t.impressions?t.position.toLocaleString("ru-RU",{maximumFractionDigits:1}):"—");
 const graph=node("div",null,"chart gw-daily"),days=m.daily||[],max=Math.max(1,...days.map(x=>x.impressions));
 e.append(node("h2","Показы по дням"));
 const byDate=new Map(days.map(x=>[x.date,x]));
 for(let i=0;i<28;i++){const d=new Date(Date.parse(m.start+"T12:00:00Z")+i*86400000).toISOString().slice(0,10),x=byDate.get(d),n=x?.impressions??0;const c=node("div",null,"barcol"),b=node("div",null,"bar");b.style.height=(n?Math.max(3,n/max*90):1)+"px";c.append(node("div",fmt(n)),b,node("div",d.slice(5)));graph.append(c)}e.append(graph);
 for(const [label,key,items] of [["Поисковые запросы","query",m.queries],["Страницы из поиска","page",m.pages]]){
 e.append(node("h2",label));if(!items?.length)e.append(node("p","Нет данных за период.","muted"));
 for(const x of items||[]){const r=line(e,x[key],fmt(x.clicks)+" / "+fmt(x.impressions));r.style.overflowWrap="anywhere";r.lastChild.style.flexShrink="0"}
 }
 e.append(node("p","Клики / показы · обновлено "+date(data.updated_at)+(stale?" · данные устарели":"")+". Данные Google с задержкой, запросы могут быть неполными. Общее число проиндексированных страниц не предоставляется этим отчётом.","muted"));
 }catch{if(g===generation){$("gsc").textContent="Search Console: не удалось получить данные.";unavailable("gsc")}}
}


const GW_PAYPAL_SCRIPT="// GoodWorld PayPal reporting only. Append to existing Code.gs.\nfunction installPayPal() {\n  syncGoodWorldPayPal();\n  ScriptApp.getProjectTriggers().filter(t=>t.getHandlerFunction()==='syncGoodWorldPayPal').forEach(t=>ScriptApp.deleteTrigger(t));\n  ScriptApp.newTrigger('syncGoodWorldPayPal').timeBased().everyHours(1).create();\n}\nfunction syncGoodWorldPayPal() {\n  const props=PropertiesService.getScriptProperties();\n  const id=props.getProperty('PAYPAL_CLIENT_ID'),secret=props.getProperty('PAYPAL_CLIENT_SECRET');\n  if(!id||!secret)throw Error('Missing PayPal script properties');\n  const base='https://api-m.paypal.com';\n  const tokenRes=UrlFetchApp.fetch(base+'/v1/oauth2/token',{\n    method:'post',headers:{Authorization:'Basic '+Utilities.base64Encode(id+':'+secret)},\n    contentType:'application/x-www-form-urlencoded',payload:'grant_type=client_credentials',muteHttpExceptions:true});\n  if(tokenRes.getResponseCode()!==200)throw Error('PayPal authorization HTTP '+tokenRes.getResponseCode());\n  const access=JSON.parse(tokenRes.getContentText()).access_token;\n  if(!access)throw Error('No PayPal access token');\n  const start=new Date('2026-11-01T00:00:00Z'),end=new Date();\n  const buckets=new Map(),seen=new Set();\n  const iso=d=>d.toISOString().replace(/\\.\\d{3}Z$/,'Z');\n  const headers={Authorization:'Bearer '+access};\n  for(let from=new Date(start);from<end;){\n    const to=new Date(Math.min(end.getTime(),from.getTime()+30*86400000-1000));\n    let pages=1;\n    for(let page=1;page<=pages;page++){\n      if(page>1000)throw Error('PayPal report exceeds page limit');\n      const q={start_date:iso(from),end_date:iso(to),transaction_type:'T0013',transaction_status:'S',fields:'transaction_info',page_size:500,page:page,balance_affecting_records:'Y'};\n      const qs=Object.entries(q).map(([k,v])=>encodeURIComponent(k)+'='+encodeURIComponent(v)).join('&');\n      const res=UrlFetchApp.fetch(base+'/v1/reporting/transactions?'+qs,{headers,muteHttpExceptions:true});\n      if(res.getResponseCode()!==200)throw Error('PayPal Transaction Search HTTP '+res.getResponseCode()+' (check permission and activation)');\n      const data=JSON.parse(res.getContentText());\n      if(!Array.isArray(data.transaction_details))throw Error('Invalid PayPal report');\n      pages=Number(data.total_pages||1);\n      if(!Number.isInteger(pages)||pages<0)throw Error('Invalid PayPal pagination');\n      for(const row of data.transaction_details){\n        const t=row.transaction_info||{},a=t.transaction_amount||{},fee=t.fee_amount;\n        if(t.transaction_event_code!=='T0013'||t.transaction_status!=='S')continue;\n        const amount=Number(a.value);\n        if(!Number.isFinite(amount))throw Error('Invalid donation amount');\n        if(amount<=0)continue;\n        if(!t.transaction_id||!(/^[A-Z]{3}$/).test(a.currency_code))throw Error('Missing donation identifier or currency');\n        const key=t.transaction_id+'|'+a.currency_code;\n        if(seen.has(key))continue;\n        seen.add(key);\n        if(fee&&fee.currency_code!==a.currency_code)throw Error('Different fee currency; manual reconciliation required');\n        const charge=fee?Math.abs(Number(fee.value)):0;\n        if(!Number.isFinite(charge))throw Error('Invalid PayPal fee');\n        const b=buckets.get(a.currency_code)||{currency:a.currency_code,count:0,gross:0,fees:0,net:0};\n        b.count++;b.gross+=amount;b.fees+=charge;buckets.set(a.currency_code,b);\n      }\n    }\n    from=new Date(to.getTime()+1000);\n  }\n  const round=n=>Math.round(n*1e6)/1e6;\n  const currencies=Array.from(buckets.values()).map(b=>({...b,gross:round(b.gross),fees:round(b.fees),net:round(b.gross-b.fees)}));\n  const result=UrlFetchApp.fetch('https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-paypal-sync',{\n    method:'post',contentType:'application/json',headers:{'x-gw-sync-token':GW_TOKEN},\n    payload:JSON.stringify({scope:'account_donation_payments',start:iso(start).slice(0,10),end:iso(end).slice(0,10),currencies}),muteHttpExceptions:true});\n  if(result.getResponseCode()!==200)throw Error('GoodWorld PayPal sync rejected: '+result.getResponseCode());\n  console.log('GoodWorld PayPal sync OK');\n}";
function paypalSetup(){
 const e=$("paypalsetup");if(!e||e.dataset.init==="yes")return;e.dataset.init="yes";
 const details=node("details"),summary=node("summary","Подключить PayPal");details.append(summary);
 details.append(node("p","Добавьте PAYPAL_CLIENT_ID и PAYPAL_CLIENT_SECRET в Script Properties существующего GoodWorld Analytics, затем вставьте код ниже в конец Code.gs и запустите installPayPal. Не публикуйте секреты.","muted"));
 const ta=node("textarea");ta.value=GW_PAYPAL_SCRIPT;ta.readOnly=true;ta.rows=8;ta.style.cssText="width:100%;margin:12px 0;background:#101827;color:#eff4fa;border:1px solid #2b384c;border-radius:8px;padding:10px;font:12px monospace";
 const btn=node("button","Скопировать дополнение PayPal");btn.type="button";btn.onclick=async()=>{try{await navigator.clipboard.writeText(ta.value);btn.textContent="Скопировано"}catch{ta.select()}};
 details.append(ta,btn);e.replaceChildren(details);
}
async function paypal(g){
 try{
 const {data,error}=await client.from("goodworld_paypal_dashboard").select("updated_at,metrics").maybeSingle();
 if(g!==generation)return;if(error||!data)throw Error();paypalSetup();
 const e=$("paypal"),m=data.metrics||{};e.replaceChildren();
 if(!data.updated_at||!Array.isArray(m.currencies)){unavailable("paypal");e.append(node("p","Ожидается первая синхронизация PayPal.","muted"));return}
 const stale=Date.now()-Date.parse(data.updated_at)>3*3600000;
 const count=m.currencies.reduce((s,c)=>s+c.count,0);
 overview("paypal",[["Платежи",fmt(count)],["После комиссий",m.currencies.length?m.currencies.map(c=>fmt(c.net)+" "+c.currency).join(" · "):"0"],["Синхронизация",date(data.updated_at),stale?"warn":"ok"]]);
 const donationCard=ownerKpi("donations","Пожертвования PayPal",m.currencies.length?m.currencies.map(c=>fmt(c.net)+" "+c.currency).join(" · "):"0",fmt(count)+" платежей · "+kpiStamp(data.updated_at,3,"После комиссий"),stale?"warn":"");donationCard.append(node("small","Расходы: не подключены"));
 e.append(node("p",m.start+" – "+m.end+" · PayPal · UTC","muted"));
 line(e,"Количество платежей",fmt(count));
 if(!count)e.append(node("p","За указанный период входящих завершённых пожертвований T0013 не найдено.","muted"));
 for(const c of m.currencies){
 const money=n=>new Intl.NumberFormat("ru-RU",{style:"currency",currency:c.currency}).format(n);
 e.append(node("h2",c.currency));line(e,"Поступления до комиссий",money(c.gross));line(e,"Комиссии платежей",money(c.fees));line(e,"После комиссий",money(c.net));line(e,"Платежи",fmt(c.count));
 }
 e.append(node("p","Обновлено: "+date(data.updated_at)+(stale?" · данные устарели":"")+". Все входящие пожертвования T0013 данного PayPal-аккаунта. Не подтверждена принадлежность каждого платежа GoodWorld. Возвраты, чарджбэки и отдельные комиссии не вычитаются; это не баланс счёта. Отчёт PayPal может запаздывать.","muted"));
 }catch{if(g===generation){$("paypal").textContent="PayPal: не удалось получить данные.";unavailable("paypal")}}
}


const GW_PROMOTION_SCRIPT="// Append to existing private GoodWorld Analytics Code.gs. Uses GW_TOKEN and GW_PROPERTY.\nfunction installPromotionTraffic() {\n  syncGoodWorldPromotionTraffic();\n  ScriptApp.getProjectTriggers().filter(t=>t.getHandlerFunction()==='syncGoodWorldPromotionTraffic').forEach(t=>ScriptApp.deleteTrigger(t));\n  ScriptApp.newTrigger('syncGoodWorldPromotionTraffic').timeBased().everyHours(1).create();\n}\nfunction syncGoodWorldPromotionTraffic() {\n  const sources=['bluesky','facebook','threads','instagram','youtube','pinterest','x','tiktok'];\n  const query=start=>{\n    const report=AnalyticsData.Properties.runReport({\n      dateRanges:[{startDate:start,endDate:'today'}],\n      dimensions:[{name:'sessionSource'},{name:'sessionMedium'}],\n      metrics:[{name:'sessions'},{name:'totalUsers'}],\n      dimensionFilter:{andGroup:{expressions:[\n        {filter:{fieldName:'sessionSource',inListFilter:{values:sources,caseSensitive:false}}},\n        {filter:{fieldName:'sessionMedium',stringFilter:{matchType:'EXACT',value:'social',caseSensitive:false}}}\n      ]}},limit:10\n    },GW_PROPERTY);\n    if(report.metadata?.subjectToThresholding||report.metadata?.dataLossFromOtherRow)throw Error('GA4 report may be incomplete');\n    const result=Object.fromEntries(sources.map(s=>[s,{sessions:0,users:0}]));\n    for(const row of report.rows||[]){\n      const source=row.dimensionValues[0].value.toLowerCase();\n      if(!result[source])continue;\n      result[source]={sessions:Number(row.metricValues[0].value),users:Number(row.metricValues[1].value)};\n    }\n    return result;\n  };\n  const payload={today:query('today'),last7:query('6daysAgo'),last30:query('29daysAgo')};\n  const r=UrlFetchApp.fetch('https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-promotion-sync',{\n    method:'post',contentType:'application/json',headers:{'x-gw-sync-token':GW_TOKEN},payload:JSON.stringify(payload),muteHttpExceptions:true});\n  if(r.getResponseCode()!==200)throw Error('GoodWorld promotion sync HTTP '+r.getResponseCode());\n  console.log('GoodWorld promotion traffic sync OK');\n}";
function promotionSetup(){
 const e=$("promotionsetup");if(e.dataset.init)return;e.dataset.init="yes";
 const d=node("details"),s=node("summary","Подключить источники переходов GA4");d.append(s,node("p","Обновите существующий блок installPromotionTraffic и syncGoodWorldPromotionTraffic в приватном Code.gs (GoodWorld Analytics), сохраните и запустите installPromotionTraffic. Не меняйте GW_TOKEN, другие функции и разрешения.","muted"));
 const ta=node("textarea");ta.value=GW_PROMOTION_SCRIPT;ta.readOnly=true;ta.rows=8;ta.style.cssText="width:100%;margin:12px 0;background:#101827;color:#eff4fa;border:1px solid #2b384c;border-radius:8px;padding:10px;font:12px monospace";
 const b=node("button","Скопировать дополнение GA4");b.type="button";b.onclick=async()=>{try{await navigator.clipboard.writeText(ta.value);b.textContent="Скопировано"}catch{ta.select()}};
 const a=node("a","Открыть Apps Script");a.href="https://script.google.com/";a.target="_blank";a.rel="noopener noreferrer";d.append(ta,b,node("p"),a);e.replaceChildren(d);
}
// Owner summary: keep metrics comparable; missing data is not zero.
let ownerSignals=null;
function ownerDay(){return new Intl.DateTimeFormat("en-CA",{timeZone:"Europe/Vienna",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());}
function renderOwnerAttention(g){
 const root=$("ownerAttention");if(!root||g!==generation||!ownerSignals||ownerSignals.g!==g)return;
 const s=ownerSignals,m=s.core?.metrics||{},o=m.outcomes||{},r=m.reserve_health||{},machine=m.edition_machine||{},review=m.edition_review||{},today=ownerDay();
 const hour=Number(new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/Vienna",hour:"2-digit",hourCycle:"h23"}).format(new Date()));
 const alerts=[],checks=[];
 const add=(title,detail,section)=>alerts.push({title,detail,section});
 const check=(title)=>checks.push(title);
 const coreFresh=freshStamp(s.core?.updated_at,4);
 if(!coreFresh)check("Редакция: снимок старше 4 часов или недоступен.");
 else{
  if(o.day===today&&hour>=12&&Number.isFinite(o.published_today)&&o.published_today<10)add("Выпуск не завершён",fmt(o.published_today)+" из 10 новостей опубликовано после 12:00.","publication");
  if(Number.isFinite(r.covered_full_days)&&r.covered_full_days<2)add("Недостаточный резерв",fmt(r.covered_full_days)+" полных выпусков. Проверьте пополнение.","reserve");
  if(o.social?.pending_claims>0)add("Публикации без подтверждения",fmt(o.social.pending_claims)+" отправок требуют сверки; повторно не публиковать.","promotion");
  if(o.contact_pending>0)add("Контактные сообщения",fmt(o.contact_pending)+" без подтверждения доставки.","work");
  const w=m.operations_watchdog||{};
  if(w.critical>0&&freshStamp(w.checked_at,4)&&w.day===today)add("Критическое предупреждение Watchdog",fmt(w.critical)+" в актуальном снимке. Проверьте технический журнал.","dispatcher");
  if(hour>=7&&hour<9&&machine.edition_date===today&&machine.ready<machine.expected)add("Ближайший выпуск: переводы",fmt(machine.ready)+" / "+fmt(machine.expected)+" машинных переводов перед публикацией.","translations");
  if(hour>=7&&hour<9&&review.edition_date===today&&review.ready<review.expected)add("Ближайший выпуск: вычитка",fmt(review.ready)+" / "+fmt(review.expected)+" проверено перед публикацией.","translations");
 }
 if(s.social){
  for(const key of ["facebook","bluesky","threads","youtube"]){
   const rows=s.social.filter(x=>x.channel===key),latest=rows[0],lm=latest?.metrics||{};
   if(!latest||!freshStamp(latest.updated_at,6)){check(key+": нет свежего отчёта");continue;}
   if(lm.state==="error")add(key+": ошибка сбора метрик","Последний отчёт: "+date(latest.updated_at)+". Проверьте подробности.","promotion");
   if(lm.workflow_status==="failure"&&freshStamp(lm.workflow_at,8)){
    add(key+": последний запуск завершился ошибкой","Подтверждённый сбой "+date(lm.workflow_at)+". Проверьте журнал и наличие публикации перед повтором.","promotion");
   }
  }
 }else check("Соцсети: отчёт недоступен.");
 if(!s.cf)check("Cloudflare: отчёт недоступен.");
 else if(s.cf.state==="error")add("Cloudflare: синхронизация не удалась","Последняя попытка: "+date(s.cf.attempted_at)+". Последние успешные значения сохраняются.","cfDetails");
 else if(!freshStamp(s.cf.updated_at,4))check("Cloudflare: нет свежего отчёта.");
 root.hidden=!alerts.length&&!checks.length;root.classList.toggle("quiet",!alerts.length);root.replaceChildren();if(alerts.length)root.append(node("h2","Требует внимания"));
  for(const a of alerts){const item=node("div",null,"attention-item");item.append(node("strong",a.title),node("p",a.detail,"muted"));const b=node("button","Подробнее");b.type="button";b.onclick=()=>{const dest=$(a.section);if(dest){const panel=dest.closest("[data-owner-panel]");if(panel)selectOwnerTab(panel.dataset.ownerPanel);const d=dest.closest("details");if(d)d.open=true;dest.scrollIntoView({block:"start",behavior:"smooth"});}};item.append(b);root.append(item);}
 if(checks.length){const d=node("details",null,"attention-checks");d.append(node("summary","Ограничения проверки ("+checks.length+")"));for(const x of checks)d.append(node("p",x,"muted"));root.append(d);}
 if(alerts.length)root.append(node("small","Сбой запуска требует сверки, а не автоматического повтора.","muted"));
}
function renderSocialSummary(data,today,dateAgo){
 const root=$("socialSummary");if(!root)return;root.replaceChildren();
 const traffic=data.find(x=>x.channel==="ga4"&&x.metrics?.state==="ok");
 const trafficFresh=traffic?.day===today&&freshStamp(traffic.updated_at,4);
 const names={youtube:"YouTube",threads:"Threads",bluesky:"Bluesky",facebook:"Facebook",instagram:"Instagram",pinterest:"Pinterest",x:"X",tiktok:"TikTok"};
 const n=v=>Number.isFinite(v)?fmt(v):"—", delta=v=>Number.isFinite(v)?(v>0?"+":"")+fmt(v):"—";
 const rows=[];
 for(const key of Object.keys(names)){
  const all=data.filter(x=>x.channel===key),latest=all[0],good=all.find(x=>x.metrics?.state!=="error"),m=good?.metrics||{},prev=all.find(x=>x.day===dateAgo(7)&&Number.isFinite(x.metrics?.followers));
  const disabled=key==="instagram"&&/disabled by owner/.test(m.error_code||"");
  const stale=good&&!freshStamp(good.updated_at,6),followers=disabled?null:m.followers;
  const change=Number.isFinite(followers)&&prev&&good?.day===today?followers-prev.metrics.followers:null;
  const name=node("div");name.append(node("strong",names[key]),node("small",disabled?"Только публикация":key==="pinterest"?"Trial":!good?"Только GA4":stale?"Снимок устарел":good.day+(latest?.metrics?.state==="error"?" · ошибка API":""),"muted"));
  const views=key==="pinterest"?m.monthly_views:key==="youtube"||key==="threads"?m.views_30d:m.reach_30d;
  const v=node("div");v.append(node("span",n(views)));if(Number.isFinite(views))v.append(node("small",key==="youtube"?"Ролики за 30 д.":key==="pinterest"?"За месяц":key==="threads"?"Посты за 30 д.":"Охват","muted"));
  const posts=key==="pinterest"?"—":n(m.posts_7d)+" / "+n(m.posts_30d);
  const ts=trafficFresh?traffic.metrics?.last7?.[key]?.sessions:null,tm=trafficFresh?traffic.metrics?.last30?.[key]?.sessions:null;
  rows.push([name,posts,v,n(followers),delta(change),n(ts)+" / "+n(tm)]);
 }
 dispatcherTable(root,["Площадка","Посты 7 / 30 д.","Просмотры / охват","Подписчики","Δ 7 д.","GA4 сессии 7 / 30 д."],rows,"social-table");
 root.append(node("p","GA4: "+(traffic?date(traffic.updated_at):"нет отчёта")+" · только размеченные UTM social с согласием. Просмотры разных платформ не складываются: YouTube — накопленные просмотры роликов, выпущенных за 30 дней. Прочерк — нет данных. Динамика подписчиков сравнивает точные даты; при отсутствии снимка не рассчитывается.","muted"));
}
async function promotion(g){
 const e=$("promotion");
 if(e.querySelector(".video-preview:not([hidden]), .video-preview-button:disabled"))return;
 try{
 const {data,error}=await client.from("goodworld_promotion_daily").select("channel,day,updated_at,metrics").order("day",{ascending:false}).limit(240);
 if(g!==generation)return;if(error)throw Error();
 promotionSetup();e.replaceChildren();
 const today=new Intl.DateTimeFormat("en-CA",{timeZone:"Europe/Vienna",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date());
 const dateAgo=n=>new Date(Date.parse(today+"T12:00:00Z")-n*86400000).toISOString().slice(0,10);
 if(ownerSignals?.g===g)ownerSignals.social=data;
 renderSocialSummary(data,today,dateAgo);
 const traffic=data.find(x=>x.channel==="ga4");
 const socialSources=["facebook","bluesky","threads","instagram","youtube","pinterest","x","tiktok"];const sessions=socialSources.map(key=>traffic?.metrics?.last30?.[key]?.sessions);const validTraffic=traffic?.day===today&&sessions.every(Number.isFinite);ownerKpi("social","Сессии из соцсетей · 30 д.",validTraffic?fmt(sessions.reduce((a,b)=>a+b,0)):"—",kpiStamp(traffic?.updated_at,3,"GA4 · только UTM social"),!validTraffic||!freshStamp(traffic?.updated_at,3)?"warn":"");
 const ytSnapshot=data.find(x=>x.channel==="youtube"&&x.metrics?.state!=="error");ownerKpi("youtube","Просмотры Shorts",fmt(ytSnapshot?.metrics?.views_30d),kpiStamp(ytSnapshot?.updated_at,4,"Ролики за 30 дней"),!freshStamp(ytSnapshot?.updated_at,4)?"warn":"");$("promotionsetup").hidden=Boolean(traffic&&traffic.metrics?.today?.threads&&traffic.metrics?.today?.instagram&&traffic.metrics?.today?.youtube&&traffic.metrics?.today?.pinterest&&traffic.metrics?.today?.x&&traffic.metrics?.today?.tiktok&&Date.now()-Date.parse(traffic.updated_at)<3*3600000);
 overview("promotion",[["Сегодня","Посты / сессии UTM"],...["facebook","bluesky","threads","instagram","youtube","pinterest"].map(key=>{const r=data.find(x=>x.channel===key);return [({facebook:"Facebook",bluesky:"Bluesky",threads:"Threads",instagram:"Instagram",youtube:"YouTube",pinterest:"Pinterest"})[key],key==="pinterest"?(r?.day===today?fmt(r.metrics?.boards_total)+" досок · Trial":"Trial"):((r?.day===today?fmt(r.metrics?.posts_today):"—")+" / "+(traffic?.day===today?fmt(traffic.metrics?.today?.[key]?.sessions):"—")),!r||r.metrics?.state!=="ok"||Date.now()-Date.parse(r.updated_at)>4*3600000?"warn":""]})]);
 const queuePanel=node("div",null,"metric promo-card");
 queuePanel.append(node("h2","Очередь видео · Reels / Shorts"));
 try{
  const {data:videos,error:queueError}=await client.from("goodworld_video_queue").select("slug,slot,title,ready_at,instagram_claimed_at,instagram_id,youtube_claimed_at,youtube_id").eq("local_day",today).order("slot");
  if(g!==generation)return;if(queueError||!Array.isArray(videos))throw Error("queue");
  const ig=videos.filter(v=>v.slot===3&&v.instagram_id).length,yt=videos.filter(v=>v.youtube_id).length,waiting=videos.filter(v=>!v.youtube_id||v.slot===3&&!v.instagram_id).length;
  const kpis=node("div",null,"promo-kpis");kpis.append(metric("Готово",fmt(videos.filter(v=>v.ready_at).length)+"/5","Сегодня"),metric("Ожидают публикации",fmt(waiting),"Из подготовленных"),metric("Опубликовано IG / YT",fmt(ig)+" / "+fmt(yt),"Из очереди"));queuePanel.append(kpis);
  const now=new Date(),hh=Number(new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/Bratislava",hour:"2-digit",hourCycle:"h23"}).format(now)),mm=Number(new Intl.DateTimeFormat("en-GB",{timeZone:"Europe/Bratislava",minute:"2-digit"}).format(now)),minutes=hh*60+mm;
  for(const [slot,t,end] of [[4,"08:20",610],[1,"12:20",850],[2,"16:20",1090],[3,"20:20",1330],[5,"23:20",1440]]){
   const v=videos.find(x=>x.slot===slot),past=minutes>=end;
   const item=node("div",null,"promo-story");
   if(v){const link=node("a",t+" · "+v.title);link.href="/stories/"+encodeURIComponent(v.slug)+".html";link.target="_blank";link.rel="noopener noreferrer";item.append(link)}
   else item.append(node("p",t+" · "+(past?"Видео не подготовлено":"Ожидает подготовки"),past?"warn":"muted"));
   if(v){
    const status=(id,claimed)=>id?"Опубликовано":claimed?"Ожидает проверки":past?"Не опубликовано":"Запланировано";
    const counters=node("div",null,"promo-counters");counters.append(node("span",v.ready_at?"Готово":"Подготовка"),node("span",slot===3?"IG: "+status(v.instagram_id,v.instagram_claimed_at):"IG: не запланировано"),node("span","YT: "+status(v.youtube_id,v.youtube_claimed_at)));item.append(counters);
    const previewButton=node("button","▶ Посмотреть видео","video-preview-button");previewButton.type="button";
    const preview=node("div",null,"video-preview");preview.hidden=true;
    previewButton.addEventListener("click",async()=>{
     if(!preview.hidden){preview.querySelector("video")?.pause();preview.replaceChildren();preview.hidden=true;previewButton.textContent="▶ Посмотреть видео";return}
     previewButton.disabled=true;previewButton.textContent="Загрузка…";
     try{
      if(!/^news-[a-z0-9-]{1,100}$/.test(v.slug)||![1,2,3,4,5].includes(v.slot))throw Error("Invalid video");
      const path="queue/"+today+"/"+v.slot+"-"+v.slug+".mp4";
      const {data:signed,error:signError}=await client.storage.from("goodworld-reels-private").createSignedUrl(path,600);
      if(!preview.isConnected||$("dashboard").hidden)return;
      if(signError||!signed?.signedUrl)throw Error("Unavailable");
      const video=document.createElement("video");video.controls=true;video.playsInline=true;video.preload="metadata";video.src=signed.signedUrl;video.setAttribute("aria-label",v.title);
      preview.replaceChildren(video);preview.hidden=false;previewButton.textContent="Скрыть видео";
      video.addEventListener("error",()=>{preview.replaceChildren(node("p","Не удалось загрузить видео. Закройте и откройте просмотр снова.","warn"));},{once:true});
     }catch{preview.replaceChildren(node("p","Видео недоступно. Проверьте авторизацию и попробуйте снова.","warn"));preview.hidden=false;previewButton.textContent="Закрыть";}
     finally{previewButton.disabled=false}
    });
    item.append(previewButton,preview);
    for(const [label,id,href] of [["Reel",v.instagram_id,"https://www.instagram.com/"],["Short",v.youtube_id,"https://www.youtube.com/shorts/"]]){if(label==="Short"&&id&&/^[A-Za-z0-9_-]{11}$/.test(id)){const a=node("a","Открыть "+label);a.href=href+id;a.target="_blank";a.rel="noopener noreferrer";item.append(a)}}
   }
   queuePanel.append(item);
  }
  queuePanel.append(node("p","Пять слотов YouTube и один вечерний Reel Instagram. Платформы публикуют независимо. Ожидание в пределах окна не считается ошибкой; неподтверждённую отправку не повторяем.","promo-note"));
 }catch{queuePanel.append(node("p","Не удалось получить состояние очереди. Не считаем отсутствующие данные нулём.","warn"))}
 e.append(queuePanel);
 const grid=node("div",null,"cols promotion-grid");
 for(const [key,title,profile] of [["bluesky","Bluesky","https://bsky.app/profile/goodworldnews.bsky.social"],["facebook","Facebook","https://www.facebook.com/1511722615351347"],["threads","Threads","https://www.threads.com/@goodworld.news.official"],["instagram","Instagram","https://www.instagram.com/goodworld.news.official/"],["youtube","YouTube","https://www.youtube.com/@GoodWorldNewsDaily"],["pinterest","Pinterest","https://www.pinterest.com/goodworldnews/"]]){
 const rows=data.filter(x=>x.channel===key),latest=rows[0],lastGood=rows.find(x=>x.metrics.state!=="error"),m=lastGood?.metrics||{},latestM=latest?.metrics||{};
 const panel=node("div",null,"metric promo-card"),h=node("h2"),a=node("a",title);a.href=profile;a.target="_blank";a.rel="noopener noreferrer";h.append(a);panel.append(h);
 const stale=!latest||Date.now()-Date.parse(latest.updated_at)>4*3600000;
 if(key==="pinterest"){
  line(panel,"Доступ API","Trial · Standard не получен","warn");
  line(panel,"Авторизация",!latest?"Ожидается синхронизация":latestM.state==="error"?"Ошибка API":"Подтверждена",latest&&latestM.state!=="error"&&!stale?"ok":"warn");
  const kpis=node("div",null,"promo-kpis");kpis.append(metric("Подписчики",fmt(m.followers),"Всего"),metric("Доски",fmt(m.boards_total),"Основной аккаунт"),metric("Пины",fmt(m.pins_total),"Основной аккаунт"));panel.append(kpis);
  line(panel,"Просмотры за месяц",fmt(m.monthly_views));
  for(const [period,label] of [["today","Сессии GA4 сегодня"],["last7","Сессии GA4 за 7 дней"],["last30","Сессии GA4 за 30 дней"]])line(panel,label,traffic?.day===today?fmt(traffic.metrics?.[period]?.pinterest?.sessions):"—");
  line(panel,"Тестовый Pin (Sandbox)",latestM.sandbox_verified?"1 · проверен":"Ожидается подтверждение",latestM.sandbox_verified?"ok":"warn");
  if(latestM.sandbox_verified&&latestM.sandbox_run_id){const r=line(panel,"Результат теста","Журнал GitHub","ok"),a=node("a","Проверка API");a.href="https://github.com/goodworldnews/goodworld/actions/runs/"+Number(latestM.sandbox_run_id);a.target="_blank";a.rel="noopener noreferrer";r.lastChild.replaceChildren(a);}
  line(panel,"Публичная автопубликация","Не включена","warn");
  if(m.oauth_expires_at)line(panel,"Токен действует до",date(new Date(m.oauth_expires_at*1000).toISOString()));
  if(latestM.state==="error")panel.append(node("p",latestM.error_code||"Ошибка синхронизации","warn"));
  if(stale||lastGood!==latest)panel.append(node("p","Данные могут быть устаревшими.","warn"));
  panel.append(node("p","Снимок: "+date(lastGood?.updated_at)+". Sandbox не входит в показатели основного аккаунта. Публичный охват Trial не подтверждён.","promo-note"));grid.append(panel);continue;
 }
 const state=!latest?"Ожидается синхронизация":latestM.state==="error"?"Ошибка API":latestM.state==="partial"?"Часть метрик недоступна":"Данные получены";
 line(panel,"Сбор данных",state,latestM.state==="ok"&&!stale?"ok":"warn");
 if(latestM.error_code)panel.append(node("p",latestM.error_code==="Engagement unavailable"?"Реакции и комментарии пока недоступны через API":latestM.error_code==="Follower count unavailable"?"Число подписчиков недоступно":latestM.error_code==="Insights permission unavailable"?"Охват и репосты требуют разрешения Instagram Insights":latestM.error_code==="Shares unavailable"?"Репосты недоступны через YouTube Data API":latestM.error_code,"warn"));
 if(stale&&latest)panel.append(node("p","Последнее обновление старше 4 часов.","warn"));
 if(lastGood&&latest!==lastGood)panel.append(node("p","Ниже последние доступные данные, не текущие.","muted"));
 const kpis=node("div",null,"promo-kpis");kpis.append(metric("Подписчики",fmt(m.followers),"Всего"),metric(key==="youtube"?"Shorts сегодня":"Посты сегодня",lastGood?.day===today?fmt(m.posts_today):"—","За сегодня"),key==="youtube"?metric("Просмотры Shorts",fmt(m.views_30d),"Ролики за 30 дней"):metric("Сессии сегодня",traffic?.day===today?fmt(traffic.metrics?.today?.[key]?.sessions):"—","GA4 · UTM"));panel.append(kpis);
 for(const n of [7,30]){
 const prev=rows.find(x=>x.day===dateAgo(n)&&x.metrics.followers!=null);
 const delta=lastGood?.day===today&&m.followers!=null&&prev?m.followers-prev.metrics.followers:null;
 line(panel,"Рост подписчиков за "+n+" дней",delta===null?"—":(delta>0?"+":"")+fmt(delta));
 }

 line(panel,key==="youtube"?"Shorts за 7 / 30 дней":"Посты за 7 / 30 дней",fmt(m.posts_7d)+" / "+fmt(m.posts_30d));
 if(key==="instagram"){line(panel,"Reels сегодня",lastGood?.day===today?fmt(m.reels_today):"—");line(panel,"Reels за 7 / 30 дней",fmt(m.reels_7d)+" / "+fmt(m.reels_30d));line(panel,"Лайки / комментарии Reels за 30 дней",fmt(m.reels_likes_30d)+" / "+fmt(m.reels_comments_30d));}
 line(panel,key==="facebook"?"Реакции на посты за 30 дней":"Лайки на постах за 30 дней",fmt(m.likes_30d));
 line(panel,"Комментарии / ответы",fmt(m.comments_30d));if(key==="youtube"){line(panel,"Всего публичных видео",fmt(m.channel_videos_total));line(panel,"Просмотры канала (всего)",fmt(m.channel_views_total));line(panel,"Просмотры роликов, опубликованных за 30 дней",fmt(m.views_30d));}else{line(panel,"Репосты",fmt(m.shares_30d));line(panel,key==="threads"?"Просмотры постов за 30 дней":"Охват",fmt(key==="threads"?m.views_30d:m.reach_30d));}
 const tr=traffic?.metrics||{};
 line(panel,"Пользователи GA4 сегодня",traffic?.day===today?fmt(tr.today?.[key]?.users):"—");
 line(panel,"Сессии GA4 сегодня",traffic?.day===today?fmt(tr.today?.[key]?.sessions):"—");
 for(const [period,label] of [["last7","Сессии GA4 за 7 дней"],["last30","Сессии GA4 за 30 дней"]]){
 line(panel,label,traffic?.day===today?fmt(tr[period]?.[key]?.sessions):"—");
 }
 const status=latestM.workflow_status,statusLabel=({success:"Успешно",failure:"Ошибка",in_progress:"Выполняется",queued:"В очереди",cancelled:"Отменён",skipped:"Пропущен",timed_out:"Тайм-аут",action_required:"Нужно действие",neutral:"Нейтрально"})[status]||"—";const wr=line(panel,"Последний запуск",statusLabel,status==="success"?"ok":status==="failure"?"warn":"");
 if(latestM.workflow_run_id){const link=node("a",statusLabel==="—"?"Журнал":statusLabel);link.href="https://github.com/goodworldnews/goodworld/actions/runs/"+Number(latestM.workflow_run_id);link.target="_blank";link.rel="noopener noreferrer";wr.lastChild.replaceChildren(link);}
 if(latestM.workflow_at)line(panel,"Время запуска",date(latestM.workflow_at));
 const stories=node("details",null,"promo-details"),ranked=(m.top||[]).filter(t=>[t.likes,t.comments,t.shares,t.views].some(v=>typeof v==="number"&&v>0));stories.append(node("summary", (key==="youtube"?"Популярные видео (":"Популярные новости (")+ranked.length+")"));
 if(!ranked.length)stories.append(node("p","Пока нет подтверждённых реакций.","muted"));
 for(const t of ranked){const r=node("div",null,"promo-story"),link=node("a",t.title||t.slug);link.href="/stories/"+encodeURIComponent(t.slug)+".html";const counters=node("div",null,"promo-counters");for(const [label,n] of [["Просмотры",t.views],["Реакции",t.likes],["Комментарии",t.comments],["Репосты",t.shares]]){const chip=node("span",label+" "+fmt(n));counters.append(chip)}r.append(link,counters);stories.append(r)}
 panel.append(stories);
 const points=rows.filter(x=>x.metrics.followers!=null&&x.day>=dateAgo(29)).slice().reverse();
 const history=node("details",null,"promo-details");history.append(node("summary","История подписчиков ("+points.length+" дн.)"));
 if(points.length<2){history.append(node("p",points.length?"Первый снимок: "+points[0].day+" · "+fmt(points[0].metrics.followers)+". График появится после второго дня наблюдений.":"История пока не накоплена.","muted"))}
 else{const chart=node("div",null,"chart gw-daily promo-history"),max=Math.max(1,...points.map(x=>x.metrics.followers));for(const p of points){const c=node("div",null,"barcol"),b=node("div",null,"bar");b.style.height=(p.metrics.followers?Math.max(3,p.metrics.followers/max*64):1)+"px";c.append(node("div",fmt(p.metrics.followers)),b,node("div",p.day.slice(8)+"."+p.day.slice(5,7)));chart.append(c)}history.append(chart)}
 panel.append(history,node("p","Снимок: "+date(lastGood?.updated_at)+" · Реакции к постам за 30 дней.","promo-note"));
 grid.append(panel);
 }
 const learning=node("div",null,"metric promo-card");learning.append(node("h2","Обучение редакционного рейтинга"));
 const yt=data.find(x=>x.channel==="youtube"),cohort=Array.isArray(yt?.metrics?.cohort)?yt.metrics.cohort:null;
 const fresh=yt&&yt.metrics.state!=="error"&&Date.now()-Date.parse(yt.updated_at)<3*3600000;
 const ageDays=v=>(Date.parse(yt.day+"T00:00:00Z")-Date.parse(v.day+"T00:00:00Z"))/86400000;
 const mature=cohort?new Set(cohort.filter(v=>Number.isFinite(v.views)&&ageDays(v)>=3&&ageDays(v)<=14).map(v=>v.slug)).size:null;
 line(learning,"Видео в полной выборке",fmt(cohort?.length));
 line(learning,"Кандидаты для обучения (3–14 дней)",fmt(mature));
 line(learning,"Режим",!fresh||!cohort?"Нет актуальной выборки":mature<20?"Накопление данных":"Оценка устойчивых сигналов",!fresh||!cohort||mature<20?"warn":"ok");
 line(learning,"Максимальная прибавка к рейтингу","+6 из 100");
 learning.append(node("p","Система сравнивает медиану просмотров в сутки для тематических признаков. Минимум 20 зрелых уникальных сюжетов, не менее 5 в каждой группе сравнения. Кандидаты по возрасту могут быть исключены сервером. Без устойчивого сигнала бонус равен нулю. Проверка фактов, права на фото и квоты категорий остаются обязательными.","promo-note"));grid.append(learning);
 const extra=node("div",null,"metric promo-card");extra.append(node("h2","Другие источники GA4"));for(const key of ["x","tiktok"]){line(extra,key==="x"?"X · сегодня / 7 / 30 дней":"TikTok · сегодня / 7 / 30 дней",traffic?.day===today?["today","last7","last30"].map(p=>fmt(traffic.metrics?.[p]?.[key]?.sessions)).join(" / "):"—");}grid.append(extra);
 e.append(grid,node("p","GA4: "+(traffic?date(traffic.updated_at):"ожидается подключение")+". Сессии GA4 с utm_medium=social и заданным utm_source; только после согласия на аналитику. Ноль не означает отсутствие всех посещений из соцсетей. Прямые и немаркированные переходы не входят в этот отчёт. Данные могут уточняться в течение 24–48 часов. Прочерк = нет данных.","promo-note"));
 }catch{if(g===generation){e.textContent="Статистика продвижения недоступна.";unavailable("promotion")}}
}


const GW_INSPECTION_SCRIPT="// Append to existing private GoodWorld Analytics Code.gs.\nfunction installIndexInspection() {\n  syncGoodWorldIndexInspection();\n  ScriptApp.getProjectTriggers().filter(t=>t.getHandlerFunction()==='syncGoodWorldIndexInspection').forEach(t=>ScriptApp.deleteTrigger(t));\n  ScriptApp.newTrigger('syncGoodWorldIndexInspection').timeBased().everyDays(1).atHour(13).inTimezone('Europe/Vienna').create();\n}\nfunction syncGoodWorldIndexInspection() {\n  const lock=LockService.getScriptLock();\n  if(!lock.tryLock(5000))throw Error('Another sync is running; retry');\n  try {\n    const site='sc-domain:goodworld.news',base='https://www.goodworld.news';\n    const day=Utilities.formatDate(new Date(),'Europe/Vienna','yyyy-MM-dd');\n    const seed=Math.floor(Date.parse(day+'T00:00:00Z')/86400000);\n    function sitemap(path){\n      const response=UrlFetchApp.fetch(base+path,{muteHttpExceptions:true,followRedirects:false});\n      if(response.getResponseCode()!==200)throw Error('Sitemap '+path+' HTTP '+response.getResponseCode());\n      const root=XmlService.parse(response.getContentText()).getRootElement();\n      if(root.getName()!=='urlset')throw Error('Unexpected sitemap format');\n      const ns=root.getNamespace();\n      return [...new Set(root.getChildren('url',ns).map(x=>x.getChildText('loc',ns)).filter(u=>typeof u==='string'&&/^https:\\/\\/www\\.goodworld\\.news\\/[A-Za-z0-9_.\\/%-]*$/.test(u)))];\n    }\n    const all=sitemap('/sitemap.xml'),news=sitemap('/news-sitemap.xml');\n    if(!all.length)throw Error('Empty main sitemap');\n    const allSet=new Set(all), selected=new Map();\n    function add(url,kind){if(allSet.has(url)&&!selected.has(url)&&selected.size<40)selected.set(url,kind);}\n    function rotate(items,n,kind){\n      const list=items.filter(u=>!selected.has(u)).sort();\n      if(!list.length)return;\n      const start=(seed*n)%list.length;\n      for(let i=0;i<Math.min(n,list.length);i++)add(list[(start+i)%list.length],kind);\n    }\n    add(base+'/','core');add(base+'/stories/','core');\n    news.slice(0,14).forEach(u=>add(u,'recent_article'));\n    rotate(all.filter(u=>/^https:\\/\\/www\\.goodworld\\.news\\/[a-z]{2,3}(?:-[A-Za-z0-9]+)?\\/$/.test(u)),6,'language_home');\n    rotate(all.filter(u=>/^https:\\/\\/www\\.goodworld\\.news\\/[a-z]{2,3}(?:-[A-Za-z0-9]+)?\\/stories\\/[^/]+\\.html$/.test(u)),10,'localized_article');\n    rotate(all.filter(u=>/^https:\\/\\/www\\.goodworld\\.news\\/stories\\/[^/]+\\.html$/.test(u)),8,'archive_article');\n    const results=[],entries=Array.from(selected.entries());\n    const auth={Authorization:'Bearer '+ScriptApp.getOAuthToken()};\n    const endpoint='https://searchconsole.googleapis.com/v1/urlInspection/index:inspect';\n    for(let i=0;i<entries.length;i+=5){\n      const batch=entries.slice(i,i+5);\n      const responses=UrlFetchApp.fetchAll(batch.map(([url])=>({url:endpoint,method:'post',contentType:'application/json',headers:auth,payload:JSON.stringify({inspectionUrl:url,siteUrl:site,languageCode:'en-US'}),muteHttpExceptions:true})));\n      responses.forEach((r,j)=>{\n        const [url,kind]=batch[j],http=r.getResponseCode();\n        if(http!==200){results.push({url,kind,verdict:'ERROR',http_error:http});return;}\n        try{\n          const x=JSON.parse(r.getContentText()).inspectionResult?.indexStatusResult;\n          if(!x||!x.verdict){results.push({url,kind,verdict:'ERROR'});return;}\n          results.push({url,kind,verdict:x.verdict,coverage:x.coverageState,indexing:x.indexingState,fetch:x.pageFetchState,robots:x.robotsTxtState,last_crawl:x.lastCrawlTime,google_canonical:x.googleCanonical,user_canonical:x.userCanonical});\n        }catch(e){results.push({url,kind,verdict:'ERROR'});}\n      });\n      if(results.some(r=>r.http_error===401||r.http_error===403||r.http_error===429))break;\n    }\n    const response=UrlFetchApp.fetch('https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-inspection-sync',{\n      method:'post',contentType:'application/json',headers:{'x-gw-sync-token':GW_TOKEN},payload:JSON.stringify({site,sitemap_total:all.length,news_sitemap_total:news.length,results}),muteHttpExceptions:true});\n    if(response.getResponseCode()!==200)throw Error('GoodWorld inspection sync HTTP '+response.getResponseCode());\n    const errors=results.filter(x=>x.verdict==='ERROR').length;\n    console.log('GoodWorld index inspection sync OK: '+results.length+' URL, '+errors+' API errors');\n    if(errors===results.length)throw Error('Google inspection unavailable; check HTTP status in dashboard');\n  } finally {lock.releaseLock();}\n}";
function inspectionSetup(hasData){
 const e=$("inspectionsetup");if(e.dataset.init)return;e.dataset.init="yes";
 const d=node("details"),s=node("summary","Подключить автоматическую проверку Google");d.open=!hasData;d.append(s,node("p","Вставьте дополнение в конец существующего приватного Code.gs (GoodWorld Analytics). Сохраните и запустите installIndexInspection. Используются текущий GW_TOKEN и разрешение webmasters.readonly. Не удаляйте существующий код.","muted"));
 const ta=node("textarea");ta.value=GW_INSPECTION_SCRIPT;ta.readOnly=true;ta.rows=8;ta.style.cssText="width:100%;margin:12px 0;background:#101827;color:#eff4fa;border:1px solid #2b384c;border-radius:8px;padding:10px;font:12px monospace";
 const b=node("button","Скопировать дополнение URL Inspection");b.type="button";b.onclick=async()=>{try{await navigator.clipboard.writeText(ta.value);b.textContent="Скопировано"}catch{ta.select()}};
 const a=node("a","Открыть Apps Script");a.href="https://script.google.com/";a.target="_blank";a.rel="noopener noreferrer";d.append(ta,b,node("p"),a);e.replaceChildren(d);
}
async function inspection(g){
 const e=$("inspection");
 try{
 const {data,error}=await client.from("goodworld_inspection_daily").select("day,updated_at,metrics").order("day",{ascending:false}).limit(30);
 if(g!==generation)return;if(error)throw Error();
 const latest=data[0],r=latest?.metrics?.results||[];
 inspectionSetup(r.some(x=>x.verdict!=="ERROR"));e.replaceChildren();
 if(!latest){unavailable("inspection");e.append(node("p","Ожидается первая проверка Google. Ноль проиндексированных страниц пока не подтверждён.","muted"));return;}
 const kinds={core:"Основные страницы",recent_article:"Свежие статьи",archive_article:"Архив статей",language_home:"Языковые главные",localized_article:"Переведённые статьи"};
 const counted=a=>({ok:a.filter(x=>x.verdict==="PASS").length,checked:a.filter(x=>x.verdict!=="ERROR").length,errors:a.filter(x=>x.verdict==="ERROR").length});
 const c=counted(r);overview("inspection",[["В индексе · выборка",fmt(c.ok)+" / "+fmt(c.checked)],["URL в sitemap",fmt(latest.metrics.sitemap_total)],["Ошибки API",fmt(c.errors),c.errors?"warn":"ok"]]);const kpis=node("div",null,"promo-kpis");kpis.append(metric("URL в sitemap",fmt(latest.metrics.sitemap_total),"Не число в индексе"),metric("В индексе",fmt(c.ok)+" / "+fmt(c.checked),"Проверенная выборка"),metric("Ошибки API",fmt(c.errors),"Не статус индексации"));e.append(kpis);
 line(e,"URL в новостной карте",fmt(latest.metrics.news_sitemap_total));
 line(e,"Последняя проверка",date(latest.updated_at),Date.now()-Date.parse(latest.updated_at)>36*3600000?"warn":"ok");
 for(const [k,label] of Object.entries(kinds)){const a=r.filter(x=>x.kind===k);if(!a.length)continue;const n=counted(a);line(e,label,fmt(n.ok)+" / "+fmt(n.checked)+(n.errors?" · ошибок "+n.errors:""));bar(e,n.ok,n.checked)}
 const canon=r.filter(x=>x.verdict!=="ERROR"&&x.google_canonical&&x.user_canonical&&x.google_canonical!==x.user_canonical);
 line(e,"Расхождения canonical",fmt(canon.length));
 const details=node("details",null,"promo-details");details.append(node("summary","Результаты по URL ("+r.length+")"));
 for(const x of r){const row=node("div",null,"promo-story"),a=node("a",x.url.replace("https://www.goodworld.news","")||"/");a.href=x.url;a.target="_blank";a.rel="noopener noreferrer";row.append(a,node("p",x.verdict==="PASS"?"В индексе · "+(x.coverage||""):x.verdict==="ERROR"?"Ошибка API "+(x.http_error||""):(x.coverage||x.verdict),x.verdict==="PASS"?"ok":"warn"));if(x.fetch)row.append(node("small","Сканирование: "+x.fetch));if(x.indexing)row.append(node("small","Индексация: "+x.indexing));if(x.last_crawl)row.append(node("small","Последний обход: "+date(x.last_crawl)));if(x.google_canonical&&x.google_canonical!==x.user_canonical)row.append(node("p","Google canonical: "+x.google_canonical,"promo-note"));details.append(row)}
 e.append(details);
 const hist=node("details",null,"promo-details");hist.append(node("summary","История проверок ("+data.length+" дн.)"));
 for(const d of data){const n=counted(d.metrics.results||[]);line(hist,d.day,n.ok+" / "+n.checked+(n.errors?" · ошибок "+n.errors:""))}e.append(hist);
 e.append(node("p","Ежедневно до 40 URL. Свежие статьи и основные страницы проверяются регулярно, остальные выбираются по ротации. Доля в индексе относится только к проверенной выборке; состав меняется. URL Inspection показывает известную Google версию, не запрашивает индексацию и не тестирует живую страницу.","promo-note"));
 }catch{if(g===generation){e.textContent="Не удалось загрузить результаты проверки индексации.";unavailable("inspection");inspectionSetup(false)}}
}

async function browserAudit(g){
 const e=$("browserAudit");
 try{
 const {data,error}=await client.from("goodworld_browser_audits").select("run_id,run_attempt,updated_at,metrics").order("run_id",{ascending:false}).order("run_attempt",{ascending:false}).limit(12);
 if(g!==generation)return;if(error)throw Error();
 e.replaceChildren();const r=data[0];if(!r){unavailable("browser");e.append(node("p","Нет результатов браузерной проверки.","muted"));return;}
 const m=r.metrics||{},ok=m.outcome==="success",fresh=Date.now()-Date.parse(r.updated_at)<36*3600000;
 overview("browser",[["Тест",ok?"Пройден":"Проверить",ok&&fresh?"ok":"warn"],["Проверки",fmt(m.passed)+" / "+fmt(m.expected_checks)],["Ошибки",fmt(m.failed),m.failed?"warn":"ok"]]);
 const k=node("div",null,"promo-kpis");k.append(metric("Последний тест",ok?"Пройден":"Проверить",fresh?"Актуальный":"Данные устарели"),metric("Проверки",fmt(m.passed)+" / "+fmt(m.expected_checks),"Пройдено"),metric("Ошибки",fmt(m.failed),"Не включает пропущенные"));e.append(k);
 line(e,"Последний отчёт",date(r.updated_at),fresh?"ok":"warn");line(e,"Проверенная версия",m.commit?.slice(0,8)||"—");
 const names={"desktop-chromium":"Chromium · ПК","mobile-chromium-320":"Chromium · 320 px","mobile-webkit-ru":"WebKit · русский","mobile-webkit-ar":"WebKit · арабский"};
 const grid=node("div",null,"cols promotion-grid");
 for(const p of m.profiles||[]){const c=node("section",null,"panel promo-card");c.append(node("h2",names[p.name]||p.name));line(c,"LCP",p.lcp_ms==null?"—":(p.lcp_ms/1000).toFixed(2)+" с",p.lcp_ms==null?"":p.lcp_ms<=2500?"ok":"warn");line(c,"CLS",p.cls==null?"—":p.cls.toFixed(3),p.cls==null?"":p.cls<=.1?"ok":"warn");line(c,"DOM готов",p.dom_content_loaded_ms==null?"—":Math.round(p.dom_content_loaded_ms)+" мс");line(c,"Передано (измерено)",p.known_transfer_bytes==null?"—":Math.round(p.known_transfer_bytes/1024)+" КБ");grid.append(c)}
 e.append(grid);
 const link=node("a","Открыть отчёт и скриншоты в GitHub");link.href="https://github.com/goodworldnews/goodworld/actions/runs/"+Number(r.run_id);link.target="_blank";link.rel="noopener noreferrer";e.append(link);
 const detail=node("details",null,"promo-details");detail.append(node("summary","Проверки ("+(m.checks||[]).length+")"));for(const c of m.checks||[])line(detail,c.name,c.passed?"OK":"Ошибка",c.passed?"ok":"error");e.append(detail);
 const hist=node("details",null,"promo-details");hist.append(node("summary","История запусков ("+data.length+")"));for(const x of data){const a=node("a",date(x.updated_at));a.href="https://github.com/goodworldnews/goodworld/actions/runs/"+Number(x.run_id);a.target="_blank";a.rel="noopener noreferrer";const row=node("div",null,"line");row.append(a,node("span",x.metrics.outcome==="success"?"Пройден":"Не пройден",x.metrics.outcome==="success"?"ok":"warn"));hist.append(row)}e.append(hist);
 e.append(node("p","Лабораторные измерения GitHub Actions, без имитации медленной сети. Не показатели реальных посетителей. Реальные аккаунты и лайки не создаются; отправка формы не выполняется.","promo-note"));
 }catch{if(g===generation){e.textContent="Не удалось загрузить результаты браузерной проверки.";unavailable("browser")}}
}


const GW_LANGUAGE_SCRIPT="// Append once to the existing private GoodWorld Analytics Code.gs.\nfunction installLanguageAudience(){\n  syncGoodWorldLanguageAudience();\n  ScriptApp.getProjectTriggers().filter(t=>t.getHandlerFunction()==='syncGoodWorldLanguageAudience').forEach(t=>ScriptApp.deleteTrigger(t));\n  ScriptApp.newTrigger('syncGoodWorldLanguageAudience').timeBased().everyDays(1).atHour(12).inTimezone('Europe/Vienna').create();\n}\nfunction syncGoodWorldLanguageAudience(){\n  const registry=JSON.parse(UrlFetchApp.fetch('https://www.goodworld.news/translation-health.json').getContentText());\n  const codes=['en',...Object.keys(registry.languages||{}).filter(c=>c!=='en')];\n  if(codes.length<2||codes.length>100||codes.some(c=>!/^[a-z]{2,3}(?:-[a-zA-Z0-9]{2,8})?$/.test(c)))throw Error('Invalid language registry');\n  const names=['last7','previous7','last30','previous30'];\n  const ranges=[{name:names[0],startDate:'7daysAgo',endDate:'yesterday'},{name:names[1],startDate:'14daysAgo',endDate:'8daysAgo'},{name:names[2],startDate:'30daysAgo',endDate:'yesterday'},{name:names[3],startDate:'60daysAgo',endDate:'31daysAgo'}];\n  const metrics=['totalUsers','screenPageViews','userEngagementDuration'];\n  const pattern=c=>c==='en'?'^/(en/)?stories/[^/]+\\\\.html$':'^/'+c+'/stories/[^/]+\\\\.html$';\n  const pageFilter=c=>({filter:{fieldName:'pagePath',stringFilter:{matchType:'FULL_REGEXP',value:pattern(c),caseSensitive:true}}});\n  const incomplete=r=>r.metadata?.subjectToThresholding||r.metadata?.dataLossFromOtherRow||(r.metadata?.samplingMetadatas||[]).some(s=>Number(s.samplesReadCount)<Number(s.samplingSpaceSize));\n  const zero=()=>({users:0,views:0,engagement_seconds:0});\n  const num=v=>{const n=Number(v);if(!Number.isFinite(n)||n<0)throw Error('Invalid GA4 metric');return Math.round(n)};\n  const languages=[];\n  for(let i=0;i<codes.length;i+=5){\n    const group=codes.slice(i,i+5);\n    const requests=group.map(c=>({dateRanges:ranges,metrics:metrics.map(name=>({name})),dimensionFilter:pageFilter(c)}));\n    const batch=AnalyticsData.Properties.batchRunReports({requests},GW_PROPERTY);\n    if(!Array.isArray(batch.reports)||batch.reports.length!==group.length)throw Error('Incomplete GA4 batch');\n    batch.reports.forEach((r,j)=>{\n      const periods=Object.fromEntries(names.map(k=>[k,incomplete(r)?null:zero()]));\n      if(!incomplete(r)){\n        const index=(r.dimensionHeaders||[]).findIndex(h=>h.name==='dateRange');\n        const mi=metrics.map(k=>(r.metricHeaders||[]).findIndex(h=>h.name===k));\n        if(r.rows?.length&&(index<0||mi.some(i=>i<0)))throw Error('GA4 report headers missing');\n        for(const row of r.rows||[]){\n          const key=row.dimensionValues[index].value;\n          if(!names.includes(key))throw Error('Unknown GA4 date range');\n          periods[key]={users:num(row.metricValues[mi[0]].value),views:num(row.metricValues[mi[1]].value),engagement_seconds:num(row.metricValues[mi[2]].value)};\n        }\n      }\n      languages.push({code:group[j],periods,shares_30d:null,likes_30d:null});\n    });\n  }\n  const events=AnalyticsData.Properties.runReport({\n    dateRanges:[{startDate:'30daysAgo',endDate:'yesterday'}],dimensions:[{name:'pagePath'},{name:'eventName'}],metrics:[{name:'eventCount'}],\n    dimensionFilter:{andGroup:{expressions:[\n      {filter:{fieldName:'pagePath',stringFilter:{matchType:'FULL_REGEXP',value:'^/([a-z]{2,3}(-[a-zA-Z0-9]{2,8})?/)?stories/[^/]+\\\\.html$',caseSensitive:true}}},\n      {filter:{fieldName:'eventName',inListFilter:{values:['share','like'],caseSensitive:true}}}\n    ]}},limit:100000\n  },GW_PROPERTY);\n  if(!incomplete(events)&&Number(events.rowCount||0)<=(events.rows||[]).length){\n    const totals=new Map(),observed=new Set();\n    for(const row of events.rows||[]){\n      const m=row.dimensionValues[0].value.match(/^\\/(?:([a-z]{2,3}(?:-[a-zA-Z0-9]{2,8})?)\\/)?stories\\/[^/]+\\.html$/);\n      if(!m)continue;\n      const code=m[1]||'en',event=row.dimensionValues[1].value;\n      if(!codes.includes(code)||!['share','like'].includes(event))continue;\n      observed.add(event);const key=code+'|'+event;totals.set(key,(totals.get(key)||0)+num(row.metricValues[0].value));\n    }\n    for(const r of languages){\n      if(observed.has('share'))r.shares_30d=totals.get(r.code+'|share')||0;\n      if(observed.has('like'))r.likes_30d=totals.get(r.code+'|like')||0;\n    }\n  }\n  const r=UrlFetchApp.fetch('https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-language-audience-sync',{\n    method:'post',contentType:'application/json',headers:{'x-gw-sync-token':GW_TOKEN},\n    payload:JSON.stringify({property_id:'561555821',languages}),muteHttpExceptions:true});\n  if(r.getResponseCode()!==200)throw Error('Language audience sync HTTP '+r.getResponseCode());\n  console.log('GoodWorld language audience sync OK: '+languages.length+' languages');\n}";
function languageSetup(hasData){
 const e=$("languageSetup");if(!e||e.dataset.init)return;e.dataset.init="yes";
 const d=node("details"),s=node("summary","Подключить ежедневный отчёт по языкам");d.append(s);d.open=!hasData;
 d.append(node("p","Вставьте этот блок один раз в конец существующего приватного Code.gs (GoodWorld Analytics), сохраните и запустите installLanguageAudience. Используются текущие GW_PROPERTY и GW_TOKEN. Другие функции не меняйте. Повторно код не добавляйте.","muted"));
 const ta=node("textarea");ta.value=GW_LANGUAGE_SCRIPT;ta.readOnly=true;ta.rows=8;ta.style.cssText="width:100%;margin:12px 0;background:#101827;color:#eff4fa;border:1px solid #2b384c;border-radius:8px;padding:10px;font:12px monospace";
 const b=node("button","Скопировать код");b.type="button";b.onclick=async()=>{try{await navigator.clipboard.writeText(ta.value);b.textContent="Скопировано"}catch{ta.select()}};
 const a=node("a","Открыть Apps Script");a.href="https://script.google.com/";a.target="_blank";a.rel="noopener noreferrer";d.append(ta,b,node("p"),a);e.replaceChildren(d);
}
function langName(code){try{return new Intl.DisplayNames(["ru"],{type:"language"}).of(code)||code}catch{return code}}
function change(now,prev){if(now==null||prev==null)return "—";if(prev===0)return now===0?"0%":"+"+fmt(now)+" с 0";const p=(now-prev)/prev*100;return (p>0?"+":"")+p.toLocaleString("ru-RU",{maximumFractionDigits:1})+"%"}
async function languageAudience(g){
 const e=$("languageAudience");if(!e)return;
 try{
 const {data,error}=await client.from("goodworld_ga4_dashboard").select("language_updated_at,language_metrics").maybeSingle();
 if(g!==generation)return;if(error||!data)throw Error();
 const rows=data.language_metrics?.languages,hasData=Array.isArray(rows)&&rows.length>0&&data.language_updated_at;
 languageSetup(hasData);e.replaceChildren();
 if(!hasData){overview("languages",[["GA4","Ожидает подключения","warn"],["Отчёт","Ежедневно"]]);e.append(node("p","Ожидается первая фактическая синхронизация. До неё статистика по языкам недоступна.","muted"));return;}
 const stale=Date.now()-Date.parse(data.language_updated_at)>36*3600000;
 const sorted=rows.slice().sort((a,b)=>(b.periods.last30?.users??-1)-(a.periods.last30?.users??-1)||a.code.localeCompare(b.code));
 const active=sorted.filter(x=>(x.periods.last30?.users||0)>0);
 const leaders=active.slice(0,3);
 overview("languages",leaders.length?leaders.map(r=>[langName(r.code),fmt(r.periods.last30.users)+" чит. / 30 д.",stale?"warn":""]):[["Языков в отчёте",fmt(rows.length)],["Читатели",sorted.some(x=>x.periods.last30===null)?"Данные неполные":"Пока 0",stale?"warn":""]]);
 e.append(node("p","Обновлено: "+date(data.language_updated_at)+(stale?" · данные устарели":"")+" · завершённые 7 и 30 дней, сравнение с предыдущими такими же периодами.","muted"));
 const scroll=node("div",null,"scroll"),table=node("table"),thead=node("thead"),tr=node("tr");
 for(const title of ["Язык","Читатели 7 д.","Рост 7 д.","Читатели 30 д.","Рост 30 д.","Просмотры статей 30 д.","Время / читателя","Share 30 д.","Like 30 д."])tr.append(node("th",title));
 thead.append(tr);const tbody=node("tbody");table.append(thead,tbody);
 for(const r of sorted){const p=r.periods,cur=p.last30,prev=p.previous30,w=p.last7,pw=p.previous7;const row=node("tr"),avg=cur?.users>0?Math.round(cur.engagement_seconds/cur.users):null;
 for(const v of [langName(r.code)+" ("+r.code+")",fmt(w?.users),change(w?.users,pw?.users),fmt(cur?.users),change(cur?.users,prev?.users),fmt(cur?.views),avg==null?"—":Math.floor(avg/60)+"м "+avg%60+"с",fmt(r.shares_30d),fmt(r.likes_30d)])row.append(node("td",v));
 tbody.append(row)}
 scroll.append(table);e.append(scroll);
 e.append(node("p","Язык определяется по URL статической статьи, а не по стране или браузеру. Уникальные читатели рассчитаны отдельно по каждому языку; один человек может читать несколько языков. Просмотры не означают дочитывание. Время взаимодействия делится на число читателей. Share / Like: только события GA4; прочерк означает отсутствие подтверждённых данных, не ноль. Сайт может иметь отдельные лайки без события GA4. Динамические страницы без языкового URL не включены. Отчёт учитывает согласие на аналитику, тестовые визиты и задержки GA4.","promo-note"));
 }catch{if(g===generation){unavailable("languages");e.textContent="Статистика по языкам недоступна.";languageSetup(false)}}
}

let cfChartDays=30;
async function renderCloudflareDetails(m,g){
 const root=$("cfDetails");if(!root||g!==generation)return;
 root.replaceChildren();
 const text=(tag,value,cls)=>node(tag,value,cls);
 const fmtN=n=>Number.isFinite(n)?fmt(Math.round(n)):"—";
 const start="2026-12-17"; // Cloudflare beacon installed on this date; earlier traffic was not measured.
 const section=(title)=>{const e=node("div",null,"panel cf-panel");e.append(node("h2",title));root.append(e);return e;};
 const trend=section("Посещаемость Cloudflare");
 const controls=node("div",null,"toolbar");const graph=node("div");trend.append(controls,graph);
 function renderTrend(){
  controls.replaceChildren();for(const n of [7,30]){const b=node("button",n+" дней",cfChartDays===n?"primary":"");b.type="button";b.setAttribute("aria-pressed",String(cfChartDays===n));b.onclick=()=>{cfChartDays=n;renderTrend();};controls.append(b);}
  graph.replaceChildren();
  if(m.daily?.state!=="ok"){graph.append(node("p","Динамика недоступна: "+(m.daily?.error||"нет отчёта"),"warn"));return;}
  const rows=(m.daily.rows||[]).slice(-cfChartDays).filter(x=>x.key>=start),max=Math.max(1,...rows.map(x=>Math.max(x.visits,x.pageviews)));
  const summary=node("div",null,"toolbar");summary.append(node("small","Визиты: "+fmtN(cfChartDays===7?m.last7?.visits:m.last30?.visits)),node("small","Просмотры: "+fmtN(cfChartDays===7?m.last7?.pageviews:m.last30?.pageviews)));graph.append(summary);
  const chart=node("div",null,"cf-chart");chart.setAttribute("aria-label","Визиты и просмотры по дням, UTC");
  for(const x of rows){const col=node("div",null,"cf-day"),bars=node("div",null,"cf-bars");
    for(const [key,cls] of [["visits","cf-visits"],["pageviews","cf-views"]]){const b=node("div",null,cls);b.style.height=(x[key]/max*100)+"%";b.title=x.key+" · "+(key==="visits"?"визиты":"просмотры")+": "+fmtN(x[key]);bars.append(b);}
    col.title=x.key+": "+fmtN(x.visits)+" визитов / "+fmtN(x.pageviews)+" просмотров";col.append(bars,node("small",x.key.slice(8)+"."+x.key.slice(5,7)));chart.append(col);
  }
  graph.append(chart,node("p","Зелёный: визиты · синий: просмотры. Измерение началось 17.12.2026; предыдущие дни не означают нулевой трафик. Сегодняшний день неполный (UTC).","muted"));
 }
 renderTrend();
 function ranked(title,report,kind){const panel=section(title);
  if(report?.state!=="ok"){panel.append(node("p","Отчёт недоступен: "+(report?.error||"нет данных"),"warn"));return;}
  const rows=report.rows||[];
  if(!rows.length){panel.append(node("p","Нет зарегистрированных данных за период.","muted"));return;}
  const max=Math.max(1,...rows.map(x=>kind==="article"?x.pageviews:x.visits));
  for(const x of rows.slice(0,10)){const value=kind==="article"?x.pageviews:x.visits;const row=node("div",null,"cf-rank");
   let label=x.key;
   if(kind==="referrer"&&x.key==="(direct or unknown)")label="Прямой / источник неизвестен";
   if(kind==="country"&&/^[A-Z]{2}$/.test(x.key)){try{label=new Intl.DisplayNames(["ru"],{type:"region"}).of(x.key)||x.key}catch{}}
   const l=node("div",null,"line");
   if(kind==="article"){const link=node("a",x.key);link.href="/stories/"+encodeURIComponent(x.key)+".html";link.dataset.cfSlug=x.key;l.append(link);}else l.append(node("span",label));
   l.append(node("span",fmtN(value), "ok"));row.append(l);
   const track=node("div",null,"cf-track"),fill=node("div");fill.style.width=(value/max*100)+"%";track.append(fill);row.append(track);panel.append(row);
  }
  panel.append(node("small",(kind==="article"?"Просмотры статей, включая языковые версии. Только статические URL.":kind==="referrer"?"Визиты по внешнему источнику; внутренние переходы исключены.":"Визиты по стране, определённой Cloudflare.")+" · последние 30 дней UTC"+(report.truncated?" · неполная выборка":"")+".","muted"));
 }
 ranked("Источники переходов",m.referrers,"referrer");
 ranked("Популярные статьи",m.articles,"article");
 ranked("Страны аудитории",m.countries,"country");
 const slugs=(m.articles?.rows||[]).slice(0,10).map(x=>x.key).filter(x=>/^news-[a-z0-9-]{1,100}$/.test(x));
 if(slugs.length){try{const {data}=await client.from("goodworld_stories").select("slug,title").in("slug",slugs).eq("status","published");if(g!==generation)return;const titles=new Map((data||[]).map(x=>[x.slug,x.title]));root.querySelectorAll("[data-cf-slug]").forEach(a=>{if(titles.get(a.dataset.cfSlug))a.textContent=titles.get(a.dataset.cfSlug);});}catch{}}
}
async function cloudflare(g){
 try{
 const {data,error}=await client.from("goodworld_cloudflare_dashboard").select("updated_at,attempted_at,metrics,state,error_code").maybeSingle();
 if(g!==generation)return;if(error||!data)throw Error();
 if(ownerSignals?.g===g)ownerSignals.cf=data;
 const m=data.metrics||{},valid=Number.isFinite(m.last30?.visits)&&Number.isFinite(m.last30?.pageviews)&&m.host==="www.goodworld.news";
 const fresh=valid&&freshStamp(data.updated_at,4)&&data.state==="ok";
 const cf=ownerKpi("cloudflare","Cloudflare · визиты за 30 д.",valid?fmt(Math.round(m.last30.visits)):"—",valid?kpiStamp(data.updated_at,4,"UTC · включая сегодня"):"API: "+(data.state==="not_configured"?"ожидает подключения":"отчёт недоступен"),fresh?"":"warn");
 if(valid){cf.append(node("small",fmt(Math.round(m.last30.pageviews))+" просмотров · 30 д."),node("small","Сегодня: "+fmt(Math.round(m.today.visits))+" визитов · за 7 д.: "+fmt(Math.round(m.last7.visits))));}
 if(valid)await renderCloudflareDetails(m,g);else if($("cfDetails"))$("cfDetails").replaceChildren(node("p","Ожидает статистику Cloudflare","muted"));
 if(data.state==="error")cf.append(node("small","Последняя попытка: "+date(data.attempted_at)+" · "+(data.error_code||"ошибка"),"warn"));
 const a=node("a","Открыть Cloudflare");a.href="https://dash.cloudflare.com/";a.target="_blank";a.rel="noopener noreferrer";cf.append(a,node("small","Визиты не равны уникальным людям. Оценочные данные; не суммировать с GA4."));
 }catch{if(g===generation){ownerKpi("cloudflare","Cloudflare · визиты за 30 д.","—","Отчёт недоступен","warn");$("cfDetails")?.replaceChildren(node("p","Отчёт Cloudflare недоступен","warn"));}}
}
async function pressNetwork(g){
 const root=$("pressNetwork");if(!root)return;
 try{
  const {data,error}=await client.from("goodworld_press_dashboard").select("updated_at,metrics").maybeSingle();
  if(g!==generation)return;if(error||!data)throw Error("unavailable");
  const m=data.metrics||{},list=Array.isArray(m.organizations)?m.organizations:[],queue=Array.isArray(m.queue)?m.queue:[];
  root.replaceChildren();
  overview("press",[["Организаций",fmt(m.sources)],["Обращения",fmt(m.contacted)],["Ответы людей",fmt(m.human_replies)],["Предложения",fmt(m.proposals)],["Публикации",fmt(m.published)]]);
  const cards=node("div",null,"result-grid");cards.append(metric("База",fmt(m.sources),"Организации"),metric("Проверить контакты",fmt(m.needs_research),"До отправки"),metric("Готовы к контакту",fmt(m.verified),"Проверенные"),metric("Обращения",fmt(m.contacted),"Уникальные организации"),metric("Автоответы",fmt(m.auto_replies),"Не партнёрства"),metric("Ответы людей",fmt(m.human_replies),"Подтверждённые"),metric("Предложения",fmt(m.proposals),"Очередь"),metric("Публикации",fmt(m.published),"Из Press Network"));root.append(cards);
  const a=node("a","Открыть форму Share your good news");a.href="/share-good-news/";a.target="_blank";a.rel="noopener noreferrer";root.append(a);
  root.append(node("p","Снимок: "+date(data.updated_at)+". Обновляется каждые 3 часа. Переписка импортируется отдельно; автоматическая отправка не включена. Только редакционные обращения; без повторного первого письма и без гарантии публикации.","muted"));
  const filter=node("select");filter.setAttribute("aria-label","Статус контакта");const statusLabels={research:"Проверить",verified:"Готов",contacted:"Написали",auto_reply:"Автоответ",replied:"Ответ",interested:"Интерес",declined:"Отказ",do_not_contact:"Не писать",partner:"Партнёр"};
  for(const [k,v] of Object.entries({all:"Все",...statusLabels})){const opt=node("option",v);opt.value=k;filter.append(opt)}
  const search=node("input");search.type="search";search.placeholder="Название организации";search.setAttribute("aria-label","Поиск организации");
  const toolbar=node("div",null,"toolbar");toolbar.append(filter,search);root.append(toolbar);
  const table=node("div");root.append(table);
  function draw(){
   table.replaceChildren();const term=search.value.toLowerCase().trim(),rows=list.filter(x=>(filter.value==="all"||x.status===filter.value)&&String(x.organization).toLowerCase().includes(term));
   dispatcherTable(table,["Организация","Статус","Пресс-контакт","Последнее обращение","Основание"],rows.map(x=>{
    const name=node("div");name.append(node("strong",x.organization));if(x.category)name.append(node("small",labels[x.category]||x.category,"muted"));
    const evidence=node("div");try{const u=new URL(x.evidence_url);if(u.protocol==="https:"){const a=node("a","Источник / статья");a.href=u.href;a.target="_blank";a.rel="noopener noreferrer";evidence.append(a)}}catch{}
    if(x.notes)evidence.append(node("small",x.notes,"muted"));
    return [name,statusLabels[x.status]||x.status,x.contact_email||"—",date(x.last_contact_at),evidence];
   }),"dispatcher-table");if(!rows.length)table.append(node("p","Нет организаций по фильтру.","muted"));
  }filter.addEventListener("change",draw);search.addEventListener("input",draw);draw();
  const q=node("details",null,"dispatcher-details");q.append(node("summary","Предложения историй ("+queue.length+")"));for(const x of queue){const p=node("div",null,"panel");p.append(node("strong",x.title||"Предложение"),node("small",date(x.created_at)+" · "+x.status,"muted"),node("p",x.proposal||""));if(x.contact_email)p.append(node("small",x.contact_email));q.append(p)}if(!queue.length)q.append(node("p","Новых предложений пока нет.","muted"));root.append(q);
 }catch{if(g===generation){root.replaceChildren(node("p","Отчёт Press Network недоступен.","warn"));unavailable("press");}}
}

async function bandwidthReport(g){
 const root=$("bandwidthReport");if(!root)return;
 const mib=n=>Number.isFinite(n)?(n/1048576).toLocaleString("ru-RU",{maximumFractionDigits:2})+" МиБ":"—";
 root.replaceChildren(node("p","Бесплатная квота Cached Egress: 5 ГБ за расчётный период; текущий цикл 20.12–20.01, льготный период по уведомлению до 27.01.2027.","muted"));
 const a=node("a","Официальный Usage Dashboard Supabase");a.href="https://supabase.com/dashboard/org/tqgewrarkhxsltyweflk/usage";a.target="_blank";a.rel="noopener noreferrer";root.append(a);
 const sample=ownerSignals?.core?.metrics?.bandwidth_sample;
 if(sample&&Number.isFinite(sample.bytes)&&Number.isFinite(Date.parse(sample.end))){
  const fresh=freshStamp(sample.end,24);
  line(root,"Cached GET · замер за 24 часа",mib(sample.bytes),sample.bytes>150000000?"warn":"ok");
  line(root,"Из них кешированные фотографии",mib(sample.photo_bytes));
  line(root,"Из них сборка сайта",mib(sample.build_bytes));
  line(root,"Фотографии · cache MISS",mib(sample.photo_miss_bytes));
  line(root,"Видео · GET, все статусы кеша",mib(sample.video_bytes));
  line(root,"Темп расхода · условные 30 суток",Number.isFinite(sample.bytes)?(sample.bytes*30/1e9).toLocaleString("ru-RU",{maximumFractionDigits:2})+" ГБ":"—",sample.bytes*30>5e9?"warn":"ok");
  line(root,"Дата окончания замера",date(sample.end)+(fresh?"":" · устарел"),fresh?"":"warn");
  root.append(node("small","Ручной замер журналов GET по Content-Length, не биллинг. Cache MISS и видео не прибавляются к cached-квоте. Прогноз условный; не означает фактический расход за месяц. Не обновляется автоматически.","muted"));
 }
 root.append(node("p","Точный месячный биллинг доступен в Supabase. Ниже — данные последней сборки, не общий расход организации.","muted"));
 try{
  const res=await fetch("/photo-performance.json",{cache:"no-store"});if(!res.ok)throw Error("report unavailable");const m=await res.json();if(g!==generation)return;
  overview("bandwidth",[["Cached GET · замер 24 ч.",mib(sample?.bytes),!freshStamp(sample?.end,24)?"warn":""],["Supabase · сборка",mib(m.supabase_download_bytes)],["Скачано оригиналов",fmt(m.supabase_downloads)],["Повторно использовано CDN",fmt(m.deployed_cache_hits)],["Отчёт",date(m.checked_at)]]);
  line(root,"Supabase: скачано за сборку",mib(m.supabase_download_bytes));line(root,"Все исходные загрузки",mib(m.origin_download_bytes));line(root,"Файлов из локального кеша",fmt(m.cache_hits));line(root,"Файлов с Cloudflare",fmt(m.deployed_cache_hits));line(root,"Не удалось оптимизировать",fmt(m.failed));line(root,"Последняя сборка",date(m.checked_at));
  root.append(node("p","Счётчики относятся к успешным загрузкам тела изображения при сборке, не к начислениям Supabase и не к трафику читателей. Целевой общий cached egress: до 150 МБ в сутки.","muted"));
 }catch{if(g===generation){unavailable("bandwidth");root.append(node("p","Отчёт сборки недоступен.","warn"));}}
}
async function refresh(){const g=++generation;ownerSignals={g};try{const {data,error}=await client.from("goodworld_owner_dashboard").select("updated_at,metrics").maybeSingle();if(g!==generation)return;if(error||!data){hide("Доступ отсутствует или сессия истекла.");return}ownerSignals.core=data;render(data);$("login").hidden=true;$("logout").hidden=false;$("dashboard").hidden=false;await Promise.allSettled([translations(g),ga4(g),languageAudience(g),gsc(g),paypal(g),promotion(g),inspection(g),browserAudit(g),cloudflare(g),pressNetwork(g),bandwidthReport(g)]);if(g===generation&&!$("dashboard").hidden){finishGrowthOverview();renderOwnerAttention(g);if(!timer)timer=setInterval(()=>{if(!$("dashboard").hidden&&!$("refresh").disabled)refresh()},3*3600000)}return g===generation&&!$("dashboard").hidden;}catch{if(g===generation){hide("Не удалось получить данные. Попробуйте снова.")}}}
if(!client){hide("Не удалось загрузить авторизацию.");return}
$("form").addEventListener("submit",async e=>{e.preventDefault();$("loginStatus").textContent="Вход...";const b=$("form").querySelector("button");b.disabled=true;try{const {error}=await client.auth.signInWithPassword({email:$("email").value.trim(),password:$("password").value});$("password").value="";if(error){hide("Не удалось войти. Проверьте данные.");return}await refresh()}catch{hide("Ошибка соединения.")}finally{b.disabled=false}});
const isFresh=(time,since)=>Boolean(time&&since&&Date.parse(time)>=Date.parse(since));
const refreshChannels={youtube:"YouTube",facebook:"Facebook",bluesky:"Bluesky",threads:"Threads",pinterest:"Pinterest"};
const externalRefreshSources={ga4:"Google Analytics",languages:"Аудитория по языкам",gsc:"Search Console",paypal:"PayPal",inspection:"Проверка URL Google"};
function refreshReportState(m){
 const social=Object.keys(refreshChannels).every(key=>isFresh(m.social?.[key]?.updated_at,m.created_at));
 const bridge=Boolean(m.google_seen_at)&&freshStamp(m.google_seen_at,0.17);
 const googleDone=["complete","partial"].includes(m.google_state);
 return {social,bridge,googleDone,dispatchFailed:["failed","unknown"].includes(m.state)};
}
function showManualResult(m,stamp,finished){
 if(!m||$("dashboard").hidden)return;
 const status=$("status"),state=refreshReportState(m);
 status.hidden=false;status.replaceChildren(node("p",(finished?"Результат запроса обновления":"Обновление источников…")+" · редакция: "+date(stamp)));
 for(const [key,label] of Object.entries(refreshChannels)){
  const v=m.social?.[key],fresh=isFresh(v?.updated_at,m.created_at);
  const msg=fresh?(v.state==="error"?"Ошибка источника":v.state==="partial"?"Частично":"Отчёт получен"):state.dispatchFailed?"Запуск не подтверждён":finished?"Ожидает подтверждения":"Ожидаем";
  line(status,label,msg+" · "+date(v?.updated_at),fresh&&v.state==="ok"?"ok":"warn");
 }
 const googleMsg=state.googleDone?(m.google_state==="complete"?"Запрос обработан":"Частично обработан"):!state.bridge?"Связка Apps Script не подтверждена":m.google_state==="running"?"Выполняется":"В очереди";
 line(status,"Google / PayPal",googleMsg,state.googleDone&&m.google_state==="complete"?"ok":"warn");
 for(const [key,label] of Object.entries(externalRefreshSources)){
  const stamp=m.external?.[key],fresh=isFresh(stamp,m.created_at);line(status,label,(fresh?"Отчёт обновлён":"Последний отчёт")+" · "+date(stamp),fresh?"ok":"muted");
 }
 const traffic=m.social?.ga4;line(status,"Переходы из соцсетей · GA4",date(traffic?.updated_at),isFresh(traffic?.updated_at,m.created_at)?"ok":"muted");
 line(status,"Instagram Insights","Отключено по настройке владельца","muted");
 const cfReason=String(m.reason||"");line(status,"Cloudflare",cfReason.includes("cloudflare_ok")?"Отчёт обновлён":cfReason.includes("cloudflare_not_configured")?"Ожидает API-ключ":cfReason.includes("cloudflare_")?"Отчёт не получен":"Ожидает подтверждения",cfReason.includes("cloudflare_ok")?"ok":"warn");
 const browserFresh=isFresh(m.external?.browser,m.created_at);const browserReason=String(m.reason||"");line(status,"Браузерный аудит",(browserFresh?"Отчёт получен":browserReason.includes("browser_dispatch_accepted")?"Запущен, отчёт ожидается":browserReason.includes("browser_rejected")?"Запуск отклонён":"Последний отчёт")+" · "+date(m.external?.browser),browserFresh?"ok":"muted");
 if(!state.bridge&&!state.googleDone)status.append(node("p","Внешние отчёты продолжают обновляться по собственному расписанию. Для принудительной синхронизации Google / PayPal нужно активировать существующий Apps Script bridge.","warn"));
 if(finished&&!state.social&&!state.dispatchFailed)status.append(node("p","Серверный запрос продолжает обрабатываться независимо от открытой страницы; неподтверждённые отчёты не считаются обновлёнными.","muted"));
}
$("refresh").addEventListener("click",async()=>{
 const button=$("refresh"),status=$("status");if(button.disabled)return;
 button.disabled=true;button.textContent="Обновление…";
 status.hidden=false;status.textContent="Пересчитываем редакцию и запрашиваем обновление статистики…";
 try{
  const {data:stamp,error}=await client.rpc("goodworld_refresh_my_dashboard");if(error)throw error;if(!stamp)throw {code:"NO_SNAPSHOT"};
  const {data:job,error:requestError}=await client.rpc("goodworld_start_manual_metrics_refresh");if(requestError)throw requestError;if(!job?.id)throw {code:"NO_REQUEST"};
  if(!await refresh())return;
  let m=null;
  for(let i=0;i<60;i++){
   if($("dashboard").hidden)return;
   const {data,error}=await client.rpc("goodworld_manual_metrics_refresh_status",{p_id:job.id});if(error)throw error;if(!data)throw {code:"NO_STATUS"};
   m=data;showManualResult(m,stamp,false);
   const s=refreshReportState(m);
   if((s.social||s.dispatchFailed)&&(s.googleDone||!s.bridge))break;
   if(i<59)await new Promise(resolve=>setTimeout(resolve,4000));
  }
  if(!await refresh())return;
  const {data:latest,error:latestError}=await client.rpc("goodworld_manual_metrics_refresh_status",{p_id:job.id});
  if(latestError)throw latestError;
  showManualResult(latest||m,stamp,true);
 }catch(e){
  const code=String(e?.code||"").replace(/[^A-Z0-9_]/gi,"").slice(0,30);
  const known={"42501":"Нет доступа владельца. Войдите заново.","57014":"Сервер не успел завершить пересчёт.","55P03":"Обновление уже выполняется.","NO_SNAPSHOT":"Сервер не подтвердил пересчёт."};
  if(!$("dashboard").hidden){status.hidden=false;status.textContent=(known[code]||"Не удалось подтвердить обновление.")+(code?" Код: "+code:"")+" Попробуйте ещё раз.";}
 }finally{button.disabled=false;button.textContent="Обновить всё";}
});
$("logout").addEventListener("click",async()=>{hide("Вы вышли.");await client.auth.signOut({scope:"local"})});client.auth.onAuthStateChange((event,session)=>{if(!session)hide("");else setTimeout(refresh,0)});client.auth.getSession().then(({data})=>{if(data.session)refresh()});
/* Owner-only photo review: uses existing RLS-protected dashboard snapshot.
   No server proxy, credentials, or automatic approvals. */
function renderPhotoReview(m){
 const root=$("photoReview");if(!root)return;
 const supply=Array.isArray(m.photo_first_supply)?m.photo_first_supply:[];
 const items=Array.isArray(m.photo_review_queue)?m.photo_review_queue:[];
 const deferred=Array.isArray(m.photo_deferred)?m.photo_deferred:[];
 const signature=JSON.stringify([supply,items,deferred]);
 if(root.dataset.signature===signature&&root.childElementCount)return;
 root.dataset.signature=signature;root.replaceChildren();
 root.append(node("h2","Фото: готовый резерв и проверка"));
 if(!supply.length){root.append(node("p","Данные очереди пока недоступны.","muted"));return;}
 const gap=supply.reduce((a,x)=>a+Number(x.strict_gap||0),0);
 const replace=supply.reduce((a,x)=>a+Number(x.replacement_gap||0),0);
 line(root,"Недостающие готовые материалы",fmt(gap));
 line(root,"Недостача проверенных текстов",fmt(replace));
 line(root,"Одобренные фото в обработке",fmt(supply.reduce((a,x)=>a+Number(x.approved_in_flight||0),0)));
 line(root,"Нужно подготовить пары текст + фото",fmt(supply.reduce((a,x)=>a+Number(x.photo_first_gap??x.strict_gap??0),0)));
 line(root,"Отложенные тексты",fmt(supply.reduce((a,x)=>a+Number(x.deferred_verified||0),0)));
 const summary=node("details");summary.append(node("summary","Состояние всех категорий"));
 for(const x of supply){line(summary,x.category,fmt(x.ready)+"/8 · ожидают фото "+fmt(x.active_verified_waiting)+" · отложено "+fmt(x.deferred_verified));}
 root.append(summary);
 function httpsUrl(value){try{const u=new URL(String(value));return u.protocol==="https:"&&!u.username&&!u.password&&!u.port?u:null;}catch{return null;}}
 function link(parent,label,value){const u=httpsUrl(value);if(!u)return;const a=node("a",label);a.href=u.href;a.target="_blank";a.rel="noopener noreferrer";a.referrerPolicy="no-referrer";parent.append(a);}
 function imageUrl(value){const u=httpsUrl(value);if(!u)return null;const p=u.pathname,h=u.hostname;return ((["upload.wikimedia.org","thumb.wikimedia.org"].includes(h)&&p.startsWith("/wikipedia/commons/"))||(h==="inaturalist-open-data.s3.amazonaws.com"&&p.startsWith("/photos/"))||(h==="www.fws.gov"&&p.startsWith("/sites/default/files/images/"))||(h==="d1ldvf68ux039x.cloudfront.net"&&p.startsWith("/thumbs/photos/"))||(h==="www.nps.gov"&&p.includes("/learn/news/images/")))?u:null;}
 root.append(node("h2","Кандидаты на визуальную проверку ("+items.length+")"));
 root.append(node("p","Просмотр открывает точный внешний файл только по нажатию. Это не подтверждение лицензии и не одобрение фотографии.","muted"));
 if(!items.length)root.append(node("p","Нет кандидатов с доступными метаданными. Поиск продолжается.","muted"));
 for(const a of items){
  const card=node("details");card.append(node("summary",a.category+" · "+a.draft_title));
  line(card,"Фото",a.photo_title||"Не указано");line(card,"Автор",a.creator||"Не указан");line(card,"Лицензия",a.license||"Не указана");line(card,"Asset ID",a.asset_id||"");
  const links=node("div",null,"toolbar");link(links,"Первоисточник новости",a.source_url);link(links,"Страница файла",a.photo_page);link(links,"Условия лицензии",a.license_url);link(links,"Оригинал в новой вкладке",a.photo_url);card.append(links);
  const u=imageUrl(a.photo_url);
  if(u){
   const b=node("button","Показать оригинал"),status=node("p","","muted");
   b.type="button";card.append(b,status);
   b.addEventListener("click",()=>{
    if(!b.isConnected)return;b.disabled=true;status.textContent="Загрузка оригинала...";
    const img=node("img");img.alt=a.photo_title||"Фото на проверке";img.style.maxWidth="100%";img.style.maxHeight="400px";img.style.objectFit="contain";img.referrerPolicy="no-referrer";
    img.addEventListener("load",()=>{status.textContent="Файл загружен. Сверьте изображение, автора, лицензию и событие."},{once:true});
    img.addEventListener("error",()=>{img.remove();status.textContent="Файл недоступен. Проверьте страницу источника или выберите другой снимок.";b.disabled=false;},{once:true});
    card.append(img);img.src=u.href;
   });
  }else card.append(node("p","Для этого хоста встроенный предпросмотр не разрешен. Используйте страницу оригинала.","muted"));
  root.append(card);
 }
 if(deferred.length){root.append(node("h2","Отложенные сюжеты"));for(const d of deferred){const row=node("div");row.append(node("p",d.category+" · "+d.draft_title),node("p",d.attempt_count+" попытки · "+d.reason,"muted"));root.append(row);}}
}
initOwnerTabs();
})();
