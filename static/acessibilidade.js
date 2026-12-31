// FydelisLab Web — áudio em pt-BR e fonte ampliável.
// Autoria: Adiel Santos Fontes (assinatura fyd_).
(function () {
  "use strict";
  var fyd_aviso = document.getElementById("audio-aviso");
  var fyd_velocidade = document.getElementById("audio-velocidade");
  var fyd_ultimo_texto = "";

  function fyd_falar(fyd_texto) {
    if (!("speechSynthesis" in window)) {
      if (fyd_aviso) {
        fyd_aviso.textContent =
          "Este navegador não tem voz para leitura. Todo o conteúdo está " +
          "em texto nesta página e funciona com leitor de tela.";
      }
      return;
    }
    window.speechSynthesis.cancel();
    fyd_ultimo_texto = fyd_texto;
    var fyd_fala = new SpeechSynthesisUtterance(fyd_texto);
    fyd_fala.lang = "pt-BR";
    fyd_fala.rate = fyd_velocidade ? parseFloat(fyd_velocidade.value) : 1;
    var fyd_vozes = window.speechSynthesis.getVoices();
    for (var i = 0; i < fyd_vozes.length; i++) {
      if (fyd_vozes[i].lang && fyd_vozes[i].lang.toLowerCase().indexOf("pt") === 0) {
        fyd_fala.voice = fyd_vozes[i];
        break;
      }
    }
    window.speechSynthesis.speak(fyd_fala);
    if (fyd_aviso) fyd_aviso.textContent = "Lendo em voz alta. Use pausar ou parar quando quiser.";
  }

  document.querySelectorAll("[data-ouvir]").forEach(function (fyd_botao) {
    fyd_botao.addEventListener("click", function () {
      var fyd_alvo = document.getElementById(fyd_botao.getAttribute("data-ouvir"));
      if (fyd_alvo) fyd_falar(fyd_alvo.innerText || fyd_alvo.textContent);
    });
  });

  var fyd_pausar = document.getElementById("audio-pausar");
  if (fyd_pausar) {
    fyd_pausar.addEventListener("click", function () {
      if (!("speechSynthesis" in window)) return;
      if (window.speechSynthesis.paused) window.speechSynthesis.resume();
      else if (window.speechSynthesis.speaking) window.speechSynthesis.pause();
      else if (fyd_ultimo_texto) fyd_falar(fyd_ultimo_texto); // repetir
    });
  }
  var fyd_parar = document.getElementById("audio-parar");
  if (fyd_parar) {
    fyd_parar.addEventListener("click", function () {
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
      if (fyd_aviso) fyd_aviso.textContent = "Áudio parado.";
    });
  }

  var fyd_tamanho = 100;
  function fyd_aplicar_fonte() {
    document.documentElement.style.fontSize = fyd_tamanho + "%";
  }
  var fyd_maior = document.getElementById("fonte-maior");
  var fyd_menor = document.getElementById("fonte-menor");
  if (fyd_maior) fyd_maior.addEventListener("click", function () {
    fyd_tamanho = Math.min(160, fyd_tamanho + 10); fyd_aplicar_fonte();
  });
  if (fyd_menor) fyd_menor.addEventListener("click", function () {
    fyd_tamanho = Math.max(80, fyd_tamanho - 10); fyd_aplicar_fonte();
  });

  var fyd_imprimir = document.getElementById("imprimir");
  if (fyd_imprimir) {
    fyd_imprimir.addEventListener("click", function () { window.print(); });
  }
})();
