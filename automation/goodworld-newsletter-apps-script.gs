// Append to the existing private GoodWorld Contact Mail Apps Script.
// Reuses GOODWORLD_MAIL_TOKEN. No new key and no hardcoded secret.
// Run installGoodWorldNewsletter once and approve MailApp access if asked.
const GW_NEWSLETTER_URL = 'https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-newsletter';
function gwNewsletterCall(payload) {
  const token = PropertiesService.getScriptProperties().getProperty('GOODWORLD_MAIL_TOKEN');
  if (!token || !/^[a-f0-9]{64}$/.test(token)) throw new Error('Existing GOODWORLD_MAIL_TOKEN is missing');
  const response = UrlFetchApp.fetch(GW_NEWSLETTER_URL, {
    method: 'post', contentType: 'application/json',
    headers: {Authorization: 'Bearer ' + token},
    payload: JSON.stringify(payload), muteHttpExceptions: true, followRedirects: false
  });
  if (response.getResponseCode() !== 200) throw new Error('Newsletter API: HTTP ' + response.getResponseCode());
  return JSON.parse(response.getContentText());
}
function pollGoodWorldNewsletter() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return;
  try {
    for (let i = 0; i < 10; i++) {
      const remaining = MailApp.getRemainingDailyQuota();
      const answer = gwNewsletterCall({action:'claim',remaining:remaining});
      if (!answer.job) return;
      const j = answer.job;
      let result = 'uncertain';
      try {
        MailApp.sendEmail({to:j.to,subject:j.subject,body:j.text,htmlBody:j.html,name:'GoodWorld Daily',replyTo:'goodworldeditorial@gmail.com'});
        result = 'sent';
      } catch (e) {
        // Do not log addresses or email contents. An uncertain send is not retried.
        console.warn('Newsletter delivery outcome uncertain');
      }
      const ack = gwNewsletterCall({action:'finish',id:j.id,result:result});
      if (!ack.ack) throw new Error('Newsletter receipt not confirmed');
      if (result !== 'sent') return;
    }
  } finally { lock.releaseLock(); }
}
function installGoodWorldNewsletter() {
  // Register and test the existing authorized mailbox first.
  pollGoodWorldNewsletter();
  ScriptApp.getProjectTriggers().filter(t=>t.getHandlerFunction()==='pollGoodWorldNewsletter').forEach(t=>ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('pollGoodWorldNewsletter').timeBased().everyMinutes(5).create();
  console.log('GoodWorld newsletter sender installed');
}