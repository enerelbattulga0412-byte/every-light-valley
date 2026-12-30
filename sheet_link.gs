// Google Sheet дотор: Extensions → Apps Script → энэ кодыг буулгана.
//  1. Дээд цэснээс «tulhuur» функцийг сонгоод Run дарна. Доорх Execution log дээр ?k=... гэсэн төгсгөл гарна.
//  2. Deploy → New deployment → Web app.  Execute as: Me.  Who has access: Anyone.  /exec-ээр төгссөн хаяг гарна.
//  3. Хувийн хаяг = /exec хаяг + ?k=...   Тоглоомын sheet_link.txt болон утасны «Өдрийн захидал»-д зөвхөн үүнийг оруулна. Бусдад өгөхгүй.
// ?k=... байхгүй хаягаар зөвхөн нийтэд зориулсан зүйл харагдана:  ?p=too — ассан дэнлүүний тоо,  ?p=shiree — #зохиол гэсэн тэмдэглэлүүд.
const YEAR = 2027, TAG = /#зохиол(?![а-яёөүa-z0-9_])/i, TAGS = /#(зохиол|код)(?![а-яёөүa-z0-9_])/gi;

function tulhuur() {
  const store = PropertiesService.getScriptProperties();
  if (!store.getProperty('k')) store.setProperty('k', (Utilities.getUuid() + Utilities.getUuid()).replace(/-/g, ''));
  console.log('Хаягийнхаа төгсгөлд залгана:  ?k=' + store.getProperty('k'));
}

const mine = e => { const k = PropertiesService.getScriptProperties().getProperty('k'); return !!k && !!e && !!e.parameter && e.parameter.k === k; };
const answer = o => ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);

function read_() {
  const ss = SpreadsheetApp.getActiveSpreadsheet(), zone = ss.getSpreadsheetTimeZone();
  const rows = name => ss.getSheetByName(name) ? ss.getSheetByName(name).getDataRange().getValues().slice(1) : [];
  const day = d => d instanceof Date ? Utilities.formatDate(d, zone, 'yyyy-MM-dd') : '';
  return { ss, rows, day };
}

function doGet(e) {
  const { rows, day } = read_(), days = rows('Өдрүүд').filter(r => day(r[0]) && (r[4] === true || String(r[5]).trim() || r[6]));
  if (!mine(e)) {
    const what = e && e.parameter && e.parameter.p;
    if (what === 'too') return answer({ lamps: days.filter(r => r[4] === true).length });
    if (what === 'shiree') return answer({ notes: days.filter(r => TAG.test(String(r[5]))).map(r => ({ date: day(r[0]), text: String(r[5]).replace(TAGS, '').trim() })).filter(n => n.text) });
    return answer({ error: 'key' });
  }
  const wishes = rows('Хүслүүд').filter(r => String(r[0]).trim()).map(r => [String(r[0]), r[1] === true, String(r[3])]);
  const goals = rows('Зорилгууд').filter(r => String(r[0]).trim()).map(r => [String(r[0]), Number(r[2]) || 0, String(r[3])]);
  return answer({ days: days.map(r => [day(r[0]), r[4] === true, String(r[5]), Number(r[6]) || 0]), wishes, goals });
}

// «Өдрийн захидал» хуудаснаас ирсэн нэг өдрийг бичнэ. Байсан тэмдэглэлийг дарж бичихгүй, ард нь залгана. Чагтыг хэзээ ч авахгүй.
function doPost(e) {
  if (!mine(e)) return answer({ error: 'key' });
  const lock = LockService.getScriptLock(); lock.waitLock(15000);
  try {
    const q = JSON.parse(e.postData.contents), note = String(q.note || '').trim().slice(0, 2000), mood = Math.round(Number(q.mood)) || 0, { ss, day } = read_(), sheet = ss.getSheetByName('Өдрүүд');
    const i = sheet.getDataRange().getValues().findIndex((r, n) => n > 0 && day(r[0]) === q.date);
    if (i < 1) return answer({ error: 'date' });
    const cell = c => sheet.getRange(i + 1, c), old = String(cell(6).getValue()).trim();
    if (q.done === true) cell(5).setValue(true);
    if (note && !old.split('\n').includes(note) && old !== note) { const all = old ? old + '\n' + note : note; cell(6).setValue(/^[=+\-@']/.test(all) ? "'" + all : all); }
    if (mood >= 1 && mood <= 5) cell(7).setValue(mood);
    SpreadsheetApp.flush();
    return answer({ ok: true, lamps: sheet.getDataRange().getValues().filter((r, n) => n > 0 && r[4] === true).length });
  } catch (err) { return answer({ error: 'write' }); } finally { lock.releaseLock(); }
}
