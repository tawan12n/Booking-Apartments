const loginBth = document.querySelector("#login");
const registerBth = document.querySelector("#register");
const loginForm = document.querySelector(".login-form");
const registerForm = document.querySelector(".register-form");

// Toggle between Login and Register forms
loginBth.addEventListener('click', () => {
    loginBth.style.backgroundColor = "#21264D";
    registerBth.style.backgroundColor = "rgba(255,255,255,0.2)";

    loginForm.style.left = "50%";
    registerForm.style.left = "-50%"; 

    // Optional: control opacity
    loginForm.style.opacity = 1;
    registerForm.style.opacity = 0;
});

registerBth.addEventListener('click', () => {
    loginBth.style.backgroundColor = "rgba(255,255,255,0.2)";
    registerBth.style.backgroundColor = "#21264D";

    loginForm.style.left = "150%";
    registerForm.style.left = "50%";

    // Optional: control opacity
    loginForm.style.opacity = 0;
    registerForm.style.opacity = 1;
});

// View Password Toggle for Login
const logInputField = document.getElementById('logPassword');
const logInputIcon = document.getElementById('log-pass-icon');

function myLogPassword() {
    if (logInputField.type === "password") {
        logInputField.type = "text";
        logInputIcon.setAttribute("name", "eye-off-outline");
    } else {
        logInputField.type = "password";
        logInputIcon.setAttribute("name", "eye-outline");
    }
}

// View Password Toggle for Register
const regInputField = document.getElementById('regPassword');
const regInputIcon = document.getElementById('reg-pass-icon');

function myRegPassword() {
    if (regInputField.type === "password") {
        regInputField.type = "text";
        regInputIcon.setAttribute("name", "eye-off-outline");
    } else {
        regInputField.type = "password";
        regInputIcon.setAttribute("name", "eye-outline");
    }
}

// Change Icon based on input in login or register form
function changIcon(value) {
    if (value.length > 0) {
        logInputIcon.setAttribute("name", "eye-outline");
        regInputIcon.setAttribute("name", "eye-outline");
    } else {
        logInputIcon.setAttribute("name", "lock-closed-outline");
        regInputIcon.setAttribute("name", "lock-closed-outline");
    }
}
