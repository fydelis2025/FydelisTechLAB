// FydelisLab Web — compartilhar badge e buscar no glossário.
// Autoria: Adiel Santos Fontes (assinatura fyd_).
(function () {
  "use strict";
  var fyd_aviso = document.getElementById("compartilhar-aviso");
  function fyd_dizer(fyd_texto) {
    if (fyd_aviso) fyd_aviso.textContent = fyd_texto;
  }
  function fyd_copiar(fyd_texto, fyd_ok) {
    function fyd_fallback() {
      var fyd_area = document.createElement("textarea");
      fyd_area.value = fyd_texto;
      document.body.appendChild(fyd_area);
      fyd_area.select();
      try { document.execCommand("copy"); fyd_dizer(fyd_ok); }
      catch (e) { fyd_dizer("Copie manualmente o texto da legenda."); }
      document.body.removeChild(fyd_area);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(fyd_texto).then(
        function () { fyd_dizer(fyd_ok); }, fyd_fallback);
    } else { fyd_fallback(); }
  }
  document.querySelectorAll("[data-copiar]").forEach(function (fyd_botao) {
    fyd_botao.addEventListener("click", function () {
      var fyd_alvo = document.getElementById(fyd_botao.getAttribute("data-copiar"));
      if (fyd_alvo) fyd_copiar(fyd_alvo.value || fyd_alvo.textContent,
                               "Legenda copiada. Cole na rede social.");
    });
  });
  document.querySelectorAll("[data-compartilhar]").forEach(function (fyd_botao) {
    fyd_botao.addEventListener("click", function () {
      var fyd_dados = {
        title: fyd_botao.getAttribute("data-titulo") || "FydelisLab",
        text: fyd_botao.getAttribute("data-texto") || "",
        url: fyd_botao.getAttribute("data-url") || window.location.href
      };
      if (navigator.share) {
        navigator.share(fyd_dados).catch(function () {
          fyd_dizer("Compartilhamento cancelado. Você pode baixar a imagem e copiar a legenda.");
        });
      } else {
        fyd_copiar(fyd_dados.text + " " + fyd_dados.url,
                   "Este navegador não tem compartilhar direto: legenda e link copiados.");
      }
    });
  });
  document.querySelectorAll("[data-filtrar]").forEach(function (fyd_campo) {
    fyd_campo.addEventListener("input", function () {
      var fyd_termo = fyd_campo.value.toLowerCase();
      var fyd_lista = document.getElementById(fyd_campo.getAttribute("data-filtrar"));
      if (!fyd_lista) return;
      var fyd_filhos = fyd_lista.children;
      for (var i = 0; i < fyd_filhos.length; i += 2) {
        var fyd_texto = (fyd_filhos[i].textContent + " " +
          (fyd_filhos[i + 1] ? fyd_filhos[i + 1].textContent : "")).toLowerCase();
        var fyd_mostrar = fyd_texto.indexOf(fyd_termo) !== -1;
        fyd_filhos[i].style.display = fyd_mostrar ? "" : "none";
        if (fyd_filhos[i + 1]) fyd_filhos[i + 1].style.display = fyd_mostrar ? "" : "none";
      }
    });
  });
})();
