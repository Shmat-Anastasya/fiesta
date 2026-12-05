/* Полноэкранная галерея с полосой миниатюр (GLightbox + свои превью) */
function initGallery(selector) {
  var lb = GLightbox({ selector: selector, touchNavigation: true, loop: true });

  function buildThumbs() {
    var box = document.querySelector(".glightbox-container");
    if (!box) return;
    var old = box.querySelector(".gl-thumbs");
    if (old) old.remove();
    var current = lb.elements[lb.index];
    var gal = current && current.gallery ? current.gallery : "";
    var strip = document.createElement("div");
    strip.className = "gl-thumbs";
    lb.elements.forEach(function (el, i) {
      if ((el.gallery || "") !== gal) return;
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "gl-thumb" + (i === lb.index ? " is-active" : "");
      btn.dataset.slide = i;
      var img = document.createElement("img");
      img.src = el.href;
      img.alt = "";
      btn.appendChild(img);
      btn.addEventListener("click", function (event) {
        event.stopPropagation();
        lb.goToSlide(i);
      });
      strip.appendChild(btn);
    });
    if (strip.children.length > 1) box.appendChild(strip);
  }

  lb.on("open", buildThumbs);
  lb.on("slide_changed", function (data) {
    var strip = document.querySelector(".gl-thumbs");
    if (!strip) {
      buildThumbs();
      strip = document.querySelector(".gl-thumbs");
      if (!strip) return;
    }
    var index = data && data.current ? data.current.slideIndex : lb.index;
    strip.querySelectorAll(".gl-thumb").forEach(function (btn) {
      btn.classList.toggle("is-active", +btn.dataset.slide === index);
    });
    var active = strip.querySelector(".gl-thumb.is-active");
    if (active && active.scrollIntoView) {
      active.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "smooth" });
    }
  });
  return lb;
}
