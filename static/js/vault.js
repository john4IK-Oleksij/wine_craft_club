function stepCartQty(inputId, delta, formId) {
  var input = document.getElementById(inputId);
  var form = document.getElementById(formId);
  if (input && form) {
    var val = parseInt(input.value, 10) || 1;
    var max = parseInt(input.max, 10) || 9999;
    var min = parseInt(input.min, 10) || 1;
    var newVal = val + delta;
    if (newVal >= min && newVal <= max) {
      sessionStorage.setItem("cart_scroll_pos", window.scrollY);
      input.value = newVal;
      form.submit();
    }
  }
}

document.addEventListener("DOMContentLoaded", function () {
  // Відновлення позиції прокрутки у кошику після зміни кількості/видалення
  var savedScrollPos = sessionStorage.getItem("cart_scroll_pos");
  if (savedScrollPos !== null) {
    window.scrollTo(0, parseInt(savedScrollPos, 10));
    sessionStorage.removeItem("cart_scroll_pos");
  }

  document.querySelectorAll(".cart-item__remove-form").forEach(function (f) {
    f.addEventListener("submit", function () {
      sessionStorage.setItem("cart_scroll_pos", window.scrollY);
    });
  });

  var toggleBtn = document.getElementById("vault-burger-toggle");
  var navMenu = document.getElementById("vault-nav-menu");

  if (toggleBtn && navMenu) {
    toggleBtn.addEventListener("click", function () {
      var isExpanded = toggleBtn.getAttribute("aria-expanded") === "true";
      toggleBtn.setAttribute("aria-expanded", !isExpanded);
      toggleBtn.classList.toggle("vault-burger-btn--active");
      navMenu.classList.toggle("is-open");
      navMenu.classList.toggle("vault-navigation--open");
    });
  }

  // Асинхронне додавання до кошика (без переходу до сторінки кошика)
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (form && (form.classList.contains("wine-detail__cart-form") || (form.action && form.action.indexOf("/cart/add/") !== -1))) {
      e.preventDefault();
      var formData = new FormData(form);
      formData.append("ajax", "1");

      var btn = form.querySelector('button[type="submit"]');
      var originalBtnHtml = btn ? btn.innerHTML : "";
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = "✓ Додано!";
      }

      fetch(form.action, {
        method: "POST",
        body: formData,
        headers: {
          "X-Requested-With": "XMLHttpRequest"
        }
      })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (data && data.cart_items_count !== undefined) {
          var badge = document.getElementById("header-cart-badge");
          if (badge) {
            badge.textContent = data.cart_items_count;
            badge.style.display = "flex";
            badge.classList.add("badge-bounce");
            setTimeout(function () {
              badge.classList.remove("badge-bounce");
            }, 300);
          }
        }
        setTimeout(function () {
          if (btn) {
            btn.disabled = false;
            btn.innerHTML = originalBtnHtml;
          }
        }, 1200);
      })
      .catch(function () {
        // Fallback: якщо щось пішло не так, відправляємо звичайною формою
        form.submit();
      });
    }
  });
});
