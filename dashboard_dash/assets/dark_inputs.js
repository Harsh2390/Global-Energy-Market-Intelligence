/* 
 * dark_inputs.js
 * Forces dark background on slider input boxes and dropdowns.
 * Runs after every Dash render cycle via MutationObserver.
 * Needed because Dash injects inline style="" that beats CSS classes.
 */

function applyDarkInputs() {
    const DARK = '#21262d';
    const TEXT = '#e6edf3';
    const BORDER = '1px solid #30363d';

    // Target all text/number input boxes (slider end-caps)
    document.querySelectorAll('input[type="text"], input[type="number"]').forEach(el => {
        el.style.setProperty('background-color', DARK, 'important');
        el.style.setProperty('color', TEXT, 'important');
        el.style.setProperty('border', BORDER, 'important');
        el.style.setProperty('border-radius', '4px', 'important');
    });

    // Dropdown control boxes
    document.querySelectorAll('.Select-control, .Select-menu-outer, .Select-option').forEach(el => {
        el.style.setProperty('background-color', DARK, 'important');
        el.style.setProperty('color', TEXT, 'important');
        el.style.setProperty('border-color', '#30363d', 'important');
    });
    document.querySelectorAll('.Select-value-label, .Select-placeholder').forEach(el => {
        el.style.setProperty('color', TEXT, 'important');
    });
}

// Run on load
document.addEventListener('DOMContentLoaded', applyDarkInputs);

// Re-run after every Dash update (Dash re-renders components on callback)
const observer = new MutationObserver(applyDarkInputs);
observer.observe(document.body, { childList: true, subtree: true });