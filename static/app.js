// Lab 04 — แสดงสถานะ Running ระหว่างที่ Flask เรียก ngspice (request แบบรอผล)
document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById("sim-form");
    const button = document.getElementById("sim-run");
    const hint = document.getElementById("sim-run-hint");
    if (!form || !button) return;

    form.addEventListener("submit", function () {
        button.disabled = true;
        button.textContent = "Running…";
        if (hint) hint.textContent = "กำลังสร้าง netlist และรัน ngspice — กรุณารอสักครู่";
    });
});
