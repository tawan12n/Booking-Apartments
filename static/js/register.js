// สลับระหว่าง Sign In กับ Sign Up โดยไม่ต้องโหลดหน้าใหม่
const tabs = document.querySelectorAll("[data-tab]");
const forms = document.querySelectorAll("[data-form]");

tabs.forEach((tab) => {
  tab.addEventListener("click", (event) => {
    event.preventDefault();
    tabs.forEach((t) => t.removeAttribute("aria-current"));
    tab.setAttribute("aria-current", "true");
    forms.forEach((form) => {
      form.hidden = form.dataset.form !== tab.dataset.tab;
    });
    document.querySelectorAll(".auth-message").forEach((m) => m.remove());
    document.title = `${tab.textContent} - KAB Apartment`;
    history.replaceState(null, "", tab.href);
  });
});

// แสดงหรือซ่อนรหัสผ่าน
document.querySelectorAll("[data-toggle-password]").forEach((button) => {
  button.addEventListener("click", () => {
    const input = document.getElementById(button.dataset.togglePassword);
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.setAttribute("aria-label", show ? "Hide password" : "Show password");
    button.firstElementChild.className = show ? "fa fa-eye-slash" : "fa fa-eye";
  });
});
