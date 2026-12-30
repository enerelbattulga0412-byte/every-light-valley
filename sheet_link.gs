// Google Sheet дотор: Extensions → Apps Script → энэ кодыг буулгана.
// Deploy → New deployment → Web app.  Execute as: Me.  Who has access: Anyone.
// Гарсан /exec хаягийг sheet_link.txt файлд хадгална. Хаягийг мэддэг хүн тэмдэглэлийг унших боломжтой тул бусдад өгөхгүй.
// Зөвхөн уншина: хүснэгтэд юу ч бичихгүй.
function doGet() {
  const ss = SpreadsheetApp.getActiveSpreadsheet(), zone = ss.getSpreadsheetTimeZone();
  const rows = name => ss.getSheetByName(name).getDataRange().getValues().slice(1);
  const day = d => d instanceof Date ? Utilities.formatDate(d, zone, 'yyyy-MM-dd') : '';
  const days = rows('Өдрүүд').filter(r => day(r[0]) && (r[4] === true || String(r[5]).trim() || r[6]))
    .map(r => [day(r[0]), r[4] === true, String(r[5]), Number(r[6]) || 0]);
  const wishes = rows('Хүслүүд').filter(r => String(r[0]).trim()).map(r => [String(r[0]), r[1] === true, String(r[3])]);
  const goals = (ss.getSheetByName('Зорилгууд') ? rows('Зорилгууд') : []).filter(r => String(r[0]).trim()).map(r => [String(r[0]), Number(r[2]) || 0, String(r[3])]);
  return ContentService.createTextOutput(JSON.stringify({ days, wishes, goals })).setMimeType(ContentService.MimeType.JSON);
}
