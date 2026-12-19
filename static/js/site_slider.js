(function () {
    document.querySelectorAll('[data-site-slider]').forEach(function (root) {
        var track = root.querySelector('[data-slider-track]');
        if (!track || track.children.length < 2) return;
        function makeBtn(label, dir) {
            var btn = document.createElement('button');
            btn.type = 'button';
            btn.setAttribute('aria-label', label);
            btn.className = 'btn btn-circle btn-sm bg-base-100 border border-base-300 hidden md:inline-flex absolute top-1/2 -translate-y-1/2 z-10 ' +
                (dir < 0 ? 'right-2' : 'left-2');
            btn.textContent = dir < 0 ? '›' : '‹';
            btn.addEventListener('click', function () {
                var step = Math.max(220, Math.round(track.clientWidth * 0.75));
                track.scrollBy({ left: dir * step, behavior: 'smooth' });
            });
            return btn;
        }
        // در RTL محور اسکرول منفی به سمت چپ (موارد بعدی) است
        root.appendChild(makeBtn('قبلی', 1));
        root.appendChild(makeBtn('بعدی', -1));
    });
})();
