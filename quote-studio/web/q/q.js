// Shared quote page (/q/<token>): the Save as PDF button prints; ?print=1 opens the print dialog on load.
(function () {
  var b = document.getElementById('printBtn');
  if (b) b.addEventListener('click', function () { window.print(); });
  try { if (new URLSearchParams(location.search).get('print') === '1') setTimeout(function () { window.print(); }, 300); } catch (e) { /* old browser */ }
})();
