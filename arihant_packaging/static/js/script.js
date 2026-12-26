document.addEventListener("DOMContentLoaded", () => {

    const ids = [
        "auto_planted",
        "auto_waste",
        "auto_missing",
        "printed",
        "print_waste",
        "print_missing",
        "glued",
        "glue_waste",
        "glue_missing"
    ];

    const val = (id) => {
        const element = document.getElementById(id);
        return Number(element?.value || 0);
    };


    function recalcProduction() {

        // ==========================================
        // 1. AUTO PLANT
        // ==========================================

        const autoPlanted = val("auto_planted");
        const autoWaste = val("auto_waste");
        const autoMissing = val("auto_missing");

        const autoAvailable =
            autoPlanted - autoWaste - autoMissing;


        // ==========================================
        // 2. PRINTING
        // ==========================================

        const printed = val("printed");
        const printWaste = val("print_waste");
        const printMissing = val("print_missing");

        // IMPORTANT:
        // Printing available = Printed - Printing Waste - Printing Missing

        const printAvailable =
            printed - printWaste - printMissing;


        // ==========================================
        // 3. GLUING
        // ==========================================

        const glued = val("glued");
        const glueWaste = val("glue_waste");
        const glueMissing = val("glue_missing");

        // IMPORTANT:
        // Gluing available = Glued - Gluing Waste - Gluing Missing

        const glueAvailable =
            glued - glueWaste - glueMissing;


        // ==========================================
        // DISPLAY CALCULATIONS
        // ==========================================

        const set = (id, value) => {
            const element = document.getElementById(id);

            if (element) {
                element.textContent =
                    Math.max(0, value).toLocaleString();
            }
        };


        set("auto_available", autoAvailable);

        set("print_available", printAvailable);

        set("glue_available", glueAvailable);


        // ==========================================
        // VALIDATION / RED BORDER
        // ==========================================

        const form = document.querySelector(".production-form");

        if (form) {

            form.querySelectorAll("input").forEach(input => {
                input.classList.remove("input-error");
            });


            // Printing quantity cannot exceed
            // Auto Plant available quantity

            const invalidPrinted =
                printed > autoAvailable;

            if (invalidPrinted) {
                [
                    "printed"
                ].forEach(id => {
                    document
                        .getElementById(id)
                        ?.classList.add("input-error");
                });
            }


            // Printing waste + missing cannot exceed
            // Printed quantity

            const invalidPrintingLoss =
                printWaste + printMissing > printed;

            if (invalidPrintingLoss) {
                [
                    "print_waste",
                    "print_missing"
                ].forEach(id => {
                    document
                        .getElementById(id)
                        ?.classList.add("input-error");
                });
            }


            // Glued quantity cannot exceed
            // Printing available quantity

            const invalidGlued =
                glued > printAvailable;

            if (invalidGlued) {
                document
                    .getElementById("glued")
                    ?.classList.add("input-error");
            }


            // Gluing waste + missing cannot exceed
            // Glued quantity

            const invalidGluingLoss =
                glueWaste + glueMissing > glued;

            if (invalidGluingLoss) {
                [
                    "glue_waste",
                    "glue_missing"
                ].forEach(id => {
                    document
                        .getElementById(id)
                        ?.classList.add("input-error");
                });
            }
        }
    }


    // ==========================================
    // RECALCULATE WHEN USER TYPES
    // ==========================================

    ids.forEach(id => {

        const element = document.getElementById(id);

        if (element) {
            element.addEventListener(
                "input",
                recalcProduction
            );
        }
    });


    // Calculate when page loads
    recalcProduction();



    // ==========================================
    // FORM VALIDATION
    // ==========================================

    document
        .querySelectorAll("form.needs-validation")
        .forEach(form => {

            form.addEventListener("submit", event => {

                if (!form.checkValidity()) {
                    event.preventDefault();
                    event.stopPropagation();
                }

                form.classList.add("was-validated");
            });
        });

});