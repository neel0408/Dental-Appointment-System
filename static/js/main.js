document.addEventListener('DOMContentLoaded', function () {
    // --- Dark Mode Switcher ---
    const themeToggleBtn = document.getElementById('theme-toggle');
    const htmlElement = document.documentElement;

    const savedTheme = localStorage.getItem('theme') || 'light';
    htmlElement.setAttribute('data-bs-theme', savedTheme);
    updateThemeIcon(savedTheme);

    if (themeToggleBtn) {
        themeToggleBtn.addEventListener('click', function () {
            const currentTheme = htmlElement.getAttribute('data-bs-theme');
            const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
            htmlElement.setAttribute('data-bs-theme', newTheme);
            localStorage.setItem('theme', newTheme);
            updateThemeIcon(newTheme);
        });
    }

    function updateThemeIcon(theme) {
        if (!themeToggleBtn) return;
        const icon = themeToggleBtn.querySelector('i');
        if (icon) {
            icon.className = theme === 'dark' ? 'fas fa-sun text-warning' : 'fas fa-moon text-primary';
        }
    }

    // --- Interactive Booking Wizard Logic ---
    const wizardForm = document.getElementById('booking-wizard-form');
    if (wizardForm) {
        let currentStep = 1;
        const totalSteps = 4;

        const nextBtn = document.getElementById('next-step-btn');
        const prevBtn = document.getElementById('prev-step-btn');
        const submitBtn = document.getElementById('submit-booking-btn');

        const serviceSelect = document.getElementById('id_service');
        const dentistSelect = document.getElementById('id_dentist');
        const dateInput = document.getElementById('id_appointment_date');
        const timeInput = document.getElementById('id_appointment_time');
        const slotsContainer = document.getElementById('time-slots-container');

        // Set min date to today
        if (dateInput) {
            const today = new Date().toISOString().split('T')[0];
            dateInput.setAttribute('min', today);
        }

        // Handle step navigation
        if (nextBtn) {
            nextBtn.addEventListener('click', function () {
                if (validateStep(currentStep)) {
                    if (currentStep === 3) {
                        updateSummary();
                    }
                    if (currentStep < totalSteps) {
                        currentStep++;
                        showStep(currentStep);
                    }
                }
            });
        }

        if (prevBtn) {
            prevBtn.addEventListener('click', function () {
                if (currentStep > 1) {
                    currentStep--;
                    showStep(currentStep);
                }
            });
        }

        function showStep(step) {
            document.querySelectorAll('.wizard-step-content').forEach(el => el.classList.add('d-none'));
            const activeStepEl = document.getElementById(`wizard-step-${step}`);
            if (activeStepEl) activeStepEl.classList.remove('d-none');

            document.querySelectorAll('.step-item').forEach((el, index) => {
                const stepNum = index + 1;
                el.classList.remove('active', 'completed');
                if (stepNum === step) {
                    el.classList.add('active');
                } else if (stepNum < step) {
                    el.classList.add('completed');
                }
            });

            if (prevBtn) prevBtn.classList.toggle('d-none', step === 1);
            if (nextBtn) nextBtn.classList.toggle('d-none', step === totalSteps);
            if (submitBtn) submitBtn.classList.toggle('d-none', step !== totalSteps);
        }

        function validateStep(step) {
            if (step === 1) {
                const selectedService = wizardForm.querySelector('input[name="service"]:checked') || serviceSelect?.value;
                if (!selectedService) {
                    showToast('Please select a dental service to continue.', 'danger');
                    return false;
                }
            } else if (step === 2) {
                const selectedDentist = wizardForm.querySelector('input[name="dentist"]:checked') || dentistSelect?.value;
                if (!selectedDentist) {
                    showToast('Please select a dentist to continue.', 'danger');
                    return false;
                }
            } else if (step === 3) {
                if (!dateInput.value) {
                    showToast('Please select an appointment date.', 'danger');
                    return false;
                }
                if (!timeInput.value) {
                    showToast('Please select an available time slot.', 'danger');
                    return false;
                }
            }
            return true;
        }

        // AJAX Fetching Available Slots
        function fetchSlots() {
            const dentistId = wizardForm.querySelector('input[name="dentist"]:checked')?.value || dentistSelect?.value;
            const dateVal = dateInput?.value;

            if (!dentistId || !dateVal || !slotsContainer) return;

            slotsContainer.innerHTML = '<div class="col-12 text-center py-4"><div class="spinner-border text-primary" role="status"></div><p class="text-muted mt-2">Checking schedule availability...</p></div>';

            fetch(`/api/get-available-slots/?dentist_id=${dentistId}&date=${dateVal}`)
                .then(response => response.json())
                .then(data => {
                    slotsContainer.innerHTML = '';
                    if (data.error) {
                        slotsContainer.innerHTML = `<div class="alert alert-warning"><i class="fas fa-exclamation-triangle me-2"></i>${data.error}</div>`;
                        return;
                    }
                    if (data.message && data.slots.length === 0) {
                        slotsContainer.innerHTML = `<div class="alert alert-info"><i class="fas fa-info-circle me-2"></i>${data.message}</div>`;
                        return;
                    }
                    if (data.slots.length === 0) {
                        slotsContainer.innerHTML = `<div class="alert alert-warning"><i class="fas fa-calendar-times me-2"></i>No available slots on this date. Please try another date.</div>`;
                        return;
                    }

                    const grid = document.createElement('div');
                    grid.className = 'slot-grid';

                    data.slots.forEach(slot => {
                        const btn = document.createElement('div');
                        btn.className = `slot-btn ${slot.is_available ? '' : 'disabled'}`;
                        btn.textContent = slot.display;
                        if (slot.is_available) {
                            btn.addEventListener('click', function () {
                                document.querySelectorAll('.slot-btn').forEach(b => b.classList.remove('selected'));
                                btn.classList.add('selected');
                                timeInput.value = slot.value;
                            });
                        }
                        grid.appendChild(btn);
                    });

                    slotsContainer.appendChild(grid);
                })
                .catch(err => {
                    console.error(err);
                    slotsContainer.innerHTML = `<div class="alert alert-danger">Failed to load time slots. Please try again.</div>`;
                });
        }

        // Listen for Dentist or Date changes
        document.querySelectorAll('input[name="dentist"]').forEach(radio => {
            radio.addEventListener('change', fetchSlots);
        });
        if (dentistSelect) dentistSelect.addEventListener('change', fetchSlots);
        if (dateInput) dateInput.addEventListener('change', fetchSlots);

        function updateSummary() {
            const serviceCard = document.querySelector('input[name="service"]:checked')?.closest('.service-select-card');
            const dentistCard = document.querySelector('input[name="dentist"]:checked')?.closest('.dentist-select-card');

            const serviceName = serviceCard?.querySelector('.service-title')?.textContent || serviceSelect?.options[serviceSelect.selectedIndex]?.text || 'Selected Service';
            const dentistName = dentistCard?.querySelector('.dentist-name')?.textContent || dentistSelect?.options[dentistSelect.selectedIndex]?.text || 'Selected Dentist';
            const dateVal = dateInput.value;
            const timeVal = timeInput.value;

            document.getElementById('summary-service').textContent = serviceName;
            document.getElementById('summary-dentist').textContent = dentistName;
            document.getElementById('summary-date').textContent = dateVal;
            document.getElementById('summary-time').textContent = timeVal;
        }
    }

    // --- Dynamic Search Filter Helper for Lists ---
    const searchInput = document.getElementById('search-filter-input');
    if (searchInput) {
        searchInput.addEventListener('input', function () {
            const query = this.value.toLowerCase();
            document.querySelectorAll('.filter-item').forEach(item => {
                const text = item.textContent.toLowerCase();
                item.style.display = text.includes(query) ? '' : 'none';
            });
        });
    }

    // --- Toast Alert Helper ---
    window.showToast = function (message, type = 'info') {
        const toastContainer = document.getElementById('toast-container');
        if (!toastContainer) return;

        const toast = document.createElement('div');
        toast.className = `toast align-items-center text-white bg-${type} border-0 show shadow-lg mb-2`;
        toast.setAttribute('role', 'alert');
        toast.innerHTML = `
            <div class="d-flex">
                <div class="toast-body"><i class="fas fa-bell me-2"></i>${message}</div>
                <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
            </div>
        `;
        toastContainer.appendChild(toast);
        setTimeout(() => {
            toast.remove();
        }, 4500);
    };
});
