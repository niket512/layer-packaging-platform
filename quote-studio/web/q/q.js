// Shared quote page (/q/<token>): the Save as PDF button prints; ?print=1 opens the print dialog on load.
(function () {
  var b = document.getElementById('printBtn');
  if (b) b.addEventListener('click', function () { window.print(); });
  // ?print=1: print once the page and its pictures have loaded, so the PDF includes the brand's photos
  var auto = function () { setTimeout(function () { window.print(); }, 300); };
  try {
    if (new URLSearchParams(location.search).get('print') === '1') {
      if (document.readyState === 'complete') auto(); else window.addEventListener('load', auto);
    }
  } catch (e) { /* old browser */ }
})();
