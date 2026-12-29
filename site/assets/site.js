/* Navigation and the two Beta-Binomial forecasts. */
(function () {
  "use strict";

  function $(id) {
    return document.getElementById(id);
  }

  var rail = $("rail");
  var toggle = $("toggle");

  function setMenu(open) {
    if (!rail || !toggle) return;
    if (open) rail.setAttribute("data-open", "");
    else rail.removeAttribute("data-open");
    toggle.setAttribute("aria-expanded", String(Boolean(open)));
  }

  if (rail && toggle) {
    var markSection = function () {
      var active = window.location.hash === "#papers" ? "papers" : "home";
      rail.querySelectorAll("nav a[data-route]").forEach(function (link) {
        if (link.dataset.route === active) link.setAttribute("aria-current", "location");
        else link.removeAttribute("aria-current");
      });
    };
    markSection();
    window.addEventListener("hashchange", markSection);

    toggle.addEventListener("click", function () {
      setMenu(!rail.hasAttribute("data-open"));
    });

    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && rail.hasAttribute("data-open")) {
        setMenu(false);
        toggle.focus();
      }
    });

    document.addEventListener("click", function (ev) {
      if (!rail.contains(ev.target)) {
        setMenu(false);
      } else if (ev.target.closest("nav a")) {
        setMenu(false);
      }
    });
  }

  var stepInput = $("step");
  var chartSvg = $("chart");
  var gapEl = $("gap");
  var nLabelEl = $("n");

  if (stepInput && chartSvg && gapEl && nLabelEl) {
    var seed = 126;
    var heads = [0];
    for (var k = 1; k <= 100; k++) {
      seed = (48271 * seed) % 2147483647;
      heads.push(heads[k - 1] + (seed / 2147483647 < 0.54 ? 1 : 0));
    }

    function drawChart() {
      var n = Math.max(0, Math.min(100, Number(stepInput.value) || 0));
      var x = function (i) { return 40 + 3.98 * i; };
      var y = function (p) { return 191 - 176 * p; };
      var pred = function (i, prior) { return (heads[i] + prior) / (i + 10); };
      var poly = function (prior, to) {
        var pts = [];
        for (var i = 0; i <= to; i++) {
          pts.push(x(i).toFixed(2) + "," + y(pred(i, prior)).toFixed(2));
        }
        return pts;
      };
      var colors = ["#00796b", "#37474f"];
      var g = '<title id="figlabel">Predicted probability of heads. ' + n + " tosses with " + heads[n] + " heads.</title>";
      [0.2, 0.5, 0.8].forEach(function (p) {
        var yp = y(p);
        g += '<path d="M40 ' + yp + ' H438" stroke="#c3d0d1" stroke-dasharray="3 4"/>';
        g += '<text x="0" y="' + (yp + 4) + '">' + Math.round(100 * p) + "%</text>";
      });
      var band = poly(2, n).concat(poly(8, n).reverse()).join(" ");
      g += '<polygon fill="#b2dfdb" opacity=".86" points="' + band + '"/>';
      g += '<path stroke="#78909c" d="M' + x(n).toFixed(2) + ' 12 V190"/>';
      [2, 8].forEach(function (prior, idx) {
        var yy = y(pred(n, prior));
        var c = colors[idx];
        var ty = yy + (idx === 1 ? -9 : 16);
        g += '<polyline fill="none" stroke="' + c + '" opacity=".22" stroke-width="1.6" points="' + poly(prior, 100).join(" ") + '"/>';
        g += '<polyline fill="none" stroke="' + c + '" stroke-linejoin="round" stroke-width="2.4" points="' + poly(prior, n).join(" ") + '"/>';
        g += '<circle cx="' + x(n).toFixed(2) + '" cy="' + yy.toFixed(2) + '" fill="' + c + '" r="4.4" stroke="#fafbfb" stroke-width="1.5"/>';
        g += '<text x="' + (x(n) + 8).toFixed(2) + '" y="' + ty.toFixed(2) + '" class="val" style="fill:' + c + ';paint-order:stroke;stroke:#fafbfb;stroke-width:5px">' + (100 * pred(n, prior)).toFixed(1) + "%</text>";
      });
      g += '<text x="40" y="202">0</text><text x="239" y="202" text-anchor="middle">50</text><text x="438" y="202" text-anchor="end">100 tosses</text>';
      chartSvg.innerHTML = g;
      gapEl.textContent = (600 / (n + 10)).toFixed(1) + " points apart";
      nLabelEl.textContent = n + " tosses \u00b7 " + heads[n] + " heads";
    }

    stepInput.addEventListener("input", drawChart);
    stepInput.addEventListener("change", drawChart);
    drawChart();
  }

})();
