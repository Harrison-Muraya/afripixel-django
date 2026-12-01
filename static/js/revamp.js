(function () {
  'use strict';

  if (document.querySelector('.about-page')) {
    document.documentElement.classList.add('js');
  }

  var menuToggle = document.querySelector('[data-mobile-menu-toggle]');
  var mobileNav = document.querySelector('[data-mobile-menu]');
  var mobileNavLinks = document.querySelectorAll('[data-mobile-menu] a');
  var desktopNavQuery = window.matchMedia('(min-width: 861px)');
  var mobileNavBackdrop = null;
  var navLockActive = false;

  function closeNestedMobilePanels() {
    document.querySelectorAll('[data-mobile-nav-menu], [data-mobile-works-menu]').forEach(function (panel) {
      panel.classList.remove('is-open');
    });
    document.querySelectorAll('[data-mobile-nav-toggle], [data-mobile-works-toggle]').forEach(function (toggle) {
      toggle.setAttribute('aria-expanded', 'false');
      toggle.classList.remove('is-open');
    });
  }

  function ensureMobileNavBackdrop() {
    if (mobileNavBackdrop) return mobileNavBackdrop;
    mobileNavBackdrop = document.querySelector('[data-mobile-nav-backdrop]');
    if (!mobileNavBackdrop) {
      mobileNavBackdrop = document.createElement('button');
      mobileNavBackdrop.type = 'button';
      mobileNavBackdrop.className = 'mobile-nav-backdrop';
      mobileNavBackdrop.setAttribute('data-mobile-nav-backdrop', '');
      mobileNavBackdrop.setAttribute('aria-label', 'Close menu');
      document.body.appendChild(mobileNavBackdrop);
      mobileNavBackdrop.addEventListener('click', function () {
        setMenuOpen(false);
      });
    }
    return mobileNavBackdrop;
  }

  function setPageInertWhileNavOpen(open) {
    document.querySelectorAll('main, .site-footer, [data-home-journey], .home-journey').forEach(function (el) {
      if (open) el.setAttribute('inert', '');
      else el.removeAttribute('inert');
    });
  }

  function clearBodyScrollLockStyles() {
    // Class-driven overflow lock only — never position:fixed on body.
    // Fixed-body + scrollTo is what freezes touch scroll after menu→navigate.
    document.documentElement.classList.remove('is-nav-open');
    document.body.classList.remove('is-nav-open');
    document.body.style.position = '';
    document.body.style.top = '';
    document.body.style.left = '';
    document.body.style.right = '';
    document.body.style.width = '';
    document.body.style.paddingRight = '';
    document.body.style.overflow = '';
    document.documentElement.style.overflow = '';
    document.body.style.touchAction = '';
    document.documentElement.style.touchAction = '';
  }

  function syncMenuChrome(open) {
    if (mobileNav) mobileNav.classList.toggle('is-open', open);
    if (menuToggle) {
      menuToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      menuToggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    }
  }

  function lockBodyForMobileNav() {
    if (navLockActive) return;
    document.documentElement.classList.add('is-nav-open');
    document.body.classList.add('is-nav-open');
    navLockActive = true;
  }

  function unlockBodyForMobileNav() {
    clearBodyScrollLockStyles();
    navLockActive = false;
  }

  function resetMobileNavState() {
    clearBodyScrollLockStyles();
    navLockActive = false;
    setPageInertWhileNavOpen(false);
    closeNestedMobilePanels();
    syncMenuChrome(false);
  }

  function setMenuOpen(open) {
    if (!menuToggle || !mobileNav) return;
    ensureMobileNavBackdrop();
    if (open) {
      lockBodyForMobileNav();
      setPageInertWhileNavOpen(true);
      syncMenuChrome(true);
      return;
    }
    unlockBodyForMobileNav();
    setPageInertWhileNavOpen(false);
    closeNestedMobilePanels();
    syncMenuChrome(false);
  }

  // Block background page scroll while the sheet is open (iOS still scrolls
  // under overflow:hidden). Allow gestures inside the open mobile nav.
  function onNavTouchMove(event) {
    if (!navLockActive || !mobileNav) return;
    if (mobileNav.contains(event.target)) return;
    if (menuToggle && menuToggle.contains(event.target)) return;
    event.preventDefault();
  }

  function isNavigatingAway(link, event) {
    if (!link || link.target === '_blank') return false;
    if (event && (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)) return false;
    var href = (link.getAttribute('href') || '').trim();
    if (!href || href === '#') return false;
    if (href.charAt(0) === '#') return false;
    if (/^(mailto:|tel:|javascript:)/i.test(href)) return false;
    try {
      var url = new URL(href, window.location.href);
      if (url.origin === window.location.origin &&
          url.pathname === window.location.pathname &&
          url.search === window.location.search) {
        return false;
      }
      return true;
    } catch (err) {
      return true;
    }
  }

  function mobileSheetFocusable() {
    if (!menuToggle || !mobileNav) return [];
    var selector = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
    var nodes = [];
    if (menuToggle.getClientRects().length) nodes.push(menuToggle);
    mobileNav.querySelectorAll(selector).forEach(function (el) {
      if (el.getClientRects().length) nodes.push(el);
    });
    return nodes;
  }

  // Always start clean (and heal bfcache restores of a locked menu).
  resetMobileNavState();
  window.addEventListener('pageshow', function () {
    resetMobileNavState();
  });
  window.addEventListener('pagehide', function () {
    // Soft clear so a cached snapshot is not left scroll-locked.
    clearBodyScrollLockStyles();
    navLockActive = false;
    setPageInertWhileNavOpen(false);
    syncMenuChrome(false);
  });
  document.addEventListener('touchmove', onNavTouchMove, { passive: false });

  if (menuToggle && mobileNav) {
    menuToggle.addEventListener('click', function () {
      setMenuOpen(!mobileNav.classList.contains('is-open'));
    });

    mobileNavLinks.forEach(function (link) {
      link.addEventListener('click', function (event) {
        if (isNavigatingAway(link, event)) {
          // Unlock without hiding the sheet, then navigate explicitly.
          // Hiding the clicked <a> (display:none) mid-click cancels default nav;
          // assign() is reliable across mobile WebKit/Chrome.
          event.preventDefault();
          unlockBodyForMobileNav();
          setPageInertWhileNavOpen(false);
          window.location.assign(link.href);
          return;
        }
        setMenuOpen(false);
      });
    });

    var closeMenuOnDesktop = function () {
      if (desktopNavQuery.matches && mobileNav.classList.contains('is-open')) {
        setMenuOpen(false);
      }
    };
    if (desktopNavQuery.addEventListener) {
      desktopNavQuery.addEventListener('change', closeMenuOnDesktop);
    } else if (desktopNavQuery.addListener) {
      desktopNavQuery.addListener(closeMenuOnDesktop);
    }
  }

  var mobileNavToggles = document.querySelectorAll('[data-mobile-nav-toggle], [data-mobile-works-toggle]');
  mobileNavToggles.forEach(function (toggle) {
    var menu = toggle.closest('.mobile-nav-split')
      ? toggle.closest('.mobile-nav-split').nextElementSibling
      : toggle.nextElementSibling;
    if (!menu || !(menu.hasAttribute('data-mobile-nav-menu') || menu.hasAttribute('data-mobile-works-menu'))) {
      return;
    }
    toggle.addEventListener('click', function () {
      var willOpen = !menu.classList.contains('is-open');
      document.querySelectorAll('[data-mobile-nav-menu], [data-mobile-works-menu]').forEach(function (otherMenu) {
        if (otherMenu === menu) return;
        if (otherMenu.contains(menu)) return; // keep ancestor menus open
        otherMenu.classList.remove('is-open');
      });
      document.querySelectorAll('[data-mobile-nav-toggle], [data-mobile-works-toggle]').forEach(function (otherToggle) {
        if (otherToggle === toggle) return;
        if (otherToggle.closest('[data-mobile-nav-menu], [data-mobile-works-menu]') === null
            && menu.closest('[data-mobile-nav-menu], [data-mobile-works-menu]')) {
          // nested toggle: do not collapse the top-level Our Works toggle
          var topMenu = menu.closest('[data-mobile-nav-menu], [data-mobile-works-menu]');
          var topToggle = topMenu && topMenu.previousElementSibling
            ? topMenu.previousElementSibling.querySelector('[data-mobile-nav-toggle], [data-mobile-works-toggle]')
            : null;
          if (otherToggle === topToggle) return;
        }
        if (menu.contains(otherToggle)) {
          otherToggle.setAttribute('aria-expanded', 'false');
          otherToggle.classList.remove('is-open');
          return;
        }
        otherToggle.setAttribute('aria-expanded', 'false');
        otherToggle.classList.remove('is-open');
      });
      menu.classList.toggle('is-open', willOpen);
      toggle.setAttribute('aria-expanded', String(willOpen));
      toggle.classList.toggle('is-open', willOpen);
    });
  });

  var desktopNavDropdowns = document.querySelectorAll('[data-nav-dropdown], [data-works-dropdown]');
  var supportsHover = window.matchMedia('(hover: hover) and (pointer: fine)').matches;

  document.querySelectorAll('[data-nav-flyout]').forEach(function (flyout) {
    var flyTrigger = flyout.querySelector('[data-nav-flyout-trigger]');
    var flyMenu = flyout.querySelector('[data-nav-flyout-menu]');
    if (!flyTrigger) return;
    var flyCloseTimer = null;
    var openFly = function (open) {
      window.clearTimeout(flyCloseTimer);
      flyout.classList.toggle('is-open', open);
      flyTrigger.setAttribute('aria-expanded', open ? 'true' : 'false');
    };
    var scheduleCloseFly = function () {
      window.clearTimeout(flyCloseTimer);
      flyCloseTimer = window.setTimeout(function () {
        openFly(false);
      }, 220);
    };
    flyTrigger.addEventListener('click', function (e) {
      // Link navigates to Custom Systems catalog; chevron toggles submenu only.
      if (e.target && e.target.closest && e.target.closest('[data-nav-flyout-chev]')) {
        e.preventDefault();
        e.stopPropagation();
        openFly(!flyout.classList.contains('is-open'));
        return;
      }
      e.stopPropagation();
    });
    if (supportsHover) {
      // Keep submenu open across trigger + panel (includes CSS hover bridge).
      [flyout, flyMenu].forEach(function (zone) {
        if (!zone) return;
        zone.addEventListener('mouseenter', function () {
          window.clearTimeout(flyCloseTimer);
          openFly(true);
        });
        zone.addEventListener('mouseleave', function (e) {
          var next = e.relatedTarget;
          if (next && (flyout.contains(next) || (flyMenu && flyMenu.contains(next)))) return;
          scheduleCloseFly();
        });
      });
    }
  });

  desktopNavDropdowns.forEach(function (dropdown) {
    var trigger = dropdown.querySelector('[data-nav-trigger], [data-works-trigger]');
    var menu = dropdown.querySelector('[data-nav-menu], [data-works-menu]');
    if (!trigger) return;

    var openTimer = null;
    var closeTimer = null;
    var triggerHref = (trigger.getAttribute('href') || '').trim();
    var navigatesOnClick = trigger.tagName === 'A' && triggerHref && triggerHref !== '#';

    var setDesktopDropdown = function (open) {
      if (open) {
        desktopNavDropdowns.forEach(function (other) {
          if (other === dropdown) return;
          other.classList.remove('is-open');
          var otherTrigger = other.querySelector('[data-nav-trigger], [data-works-trigger]');
          if (otherTrigger) otherTrigger.setAttribute('aria-expanded', 'false');
        });
      } else {
        dropdown.querySelectorAll('[data-nav-flyout].is-open').forEach(function (fly) {
          fly.classList.remove('is-open');
          var ft = fly.querySelector('[data-nav-flyout-trigger]');
          if (ft) ft.setAttribute('aria-expanded', 'false');
        });
      }
      dropdown.classList.toggle('is-open', open);
      trigger.setAttribute('aria-expanded', open ? 'true' : 'false');
    };

    trigger.addEventListener('click', function (e) {
      // Words follow the href (Our Works hub). Chevron toggles the menu only.
      if (navigatesOnClick) {
        if (e.target && e.target.closest && e.target.closest('[data-nav-chev]')) {
          e.preventDefault();
          setDesktopDropdown(!dropdown.classList.contains('is-open'));
        }
        return;
      }
      e.preventDefault();
      setDesktopDropdown(!dropdown.classList.contains('is-open'));
    });

    trigger.addEventListener('keydown', function (e) {
      // Enter activates the link. Arrow keys open the menu without navigating.
      if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
      if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault();
      setDesktopDropdown(true);
      if (!menu) return;
      var firstItem = menu.querySelector('a[href], button:not([disabled])');
      if (firstItem && typeof firstItem.focus === 'function') firstItem.focus();
    });

    if (supportsHover) {
      dropdown.addEventListener('mouseenter', function () {
        window.clearTimeout(closeTimer);
        openTimer = window.setTimeout(function () {
          setDesktopDropdown(true);
        }, 80);
      });
      dropdown.addEventListener('mouseleave', function () {
        window.clearTimeout(openTimer);
        // Longer grace so users can reach the side case-study panel.
        closeTimer = window.setTimeout(function () {
          setDesktopDropdown(false);
        }, 280);
      });
    }

    if (menu) {
      menu.querySelectorAll('a').forEach(function (link) {
        link.addEventListener('click', function () {
          setDesktopDropdown(false);
        });
      });
    }
  });

  document.addEventListener('click', function (e) {
    if (menuToggle && mobileNav && mobileNav.classList.contains('is-open')) {
      if (!mobileNav.contains(e.target) && !menuToggle.contains(e.target)) {
        setMenuOpen(false);
      }
    }
    desktopNavDropdowns.forEach(function (dropdown) {
      if (!dropdown.contains(e.target)) {
        dropdown.classList.remove('is-open');
        var trigger = dropdown.querySelector('[data-nav-trigger], [data-works-trigger]');
        if (trigger) trigger.setAttribute('aria-expanded', 'false');
      }
    });
  });

  document.addEventListener('keydown', function (e) {
    var menuOpen = !!(mobileNav && mobileNav.classList.contains('is-open'));
    if (e.key === 'Escape' || e.key === 'Esc') {
      if (menuOpen) {
        e.preventDefault();
        setMenuOpen(false);
        if (menuToggle && typeof menuToggle.focus === 'function') menuToggle.focus();
        return;
      }
      var openDropdowns = document.querySelectorAll('[data-nav-dropdown].is-open, [data-works-dropdown].is-open');
      if (!openDropdowns.length) return;
      e.preventDefault();
      openDropdowns.forEach(function (dropdown, index) {
        dropdown.classList.remove('is-open');
        var trigger = dropdown.querySelector('[data-nav-trigger], [data-works-trigger]');
        if (!trigger) return;
        trigger.setAttribute('aria-expanded', 'false');
        if (index === 0 && typeof trigger.focus === 'function') trigger.focus();
      });
      return;
    }
    if (!menuOpen || e.key !== 'Tab') return;
    var items = mobileSheetFocusable();
    if (!items.length) return;
    var first = items[0];
    var last = items[items.length - 1];
    var active = document.activeElement;
    var inside = active === menuToggle || (mobileNav && mobileNav.contains(active));
    if (e.shiftKey) {
      if (!inside || active === first) {
        e.preventDefault();
        last.focus();
      }
    } else if (!inside || active === last) {
      e.preventDefault();
      first.focus();
    }
  });

  (function initHeaderScroll() {
    var header = document.querySelector('.site-header');
    if (!header) return;
    var scrolled = false;
    var queued = false;
    var onAt = 32;
    var offAt = 16;
    function applyScrollState() {
      queued = false;
      var y = window.pageYOffset || document.documentElement.scrollTop || 0;
      if (!scrolled && y >= onAt) scrolled = true;
      else if (scrolled && y <= offAt) scrolled = false;
      header.classList.toggle('is-scrolled', scrolled);
    }
    applyScrollState();
    window.addEventListener('scroll', function () {
      if (queued) return;
      queued = true;
      window.requestAnimationFrame(applyScrollState);
    }, { passive: true });
    window.requestAnimationFrame(function () {
      header.classList.add('is-nav-ready');
    });
  })();

  var hero = document.querySelector('.hero-afripixel[data-home-hero], .hero-afripixel');

  function activateHeroMotion() {
    if (!hero || hero.getAttribute('data-hero-activated') === 'true') return;
    hero.setAttribute('data-hero-activated', 'true');
    hero.classList.add('is-active');
    hero.querySelectorAll('.hero-afripixel__network .lsa-path').forEach(function (path) {
      path.classList.add('is-drawn');
    });
  }

  if (hero) {
    var heroReduceMotion =
      window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!heroReduceMotion) {
      hero.classList.add('lsa-motion');
      void hero.offsetWidth;
    }
    (function initHeroBgVideo() {
      var video = hero.querySelector('[data-hero-bg-video]');
      if (!video) return;
      video.muted = true;
      video.defaultMuted = true;
      video.setAttribute('muted', '');
      video.playsInline = true;
      function pauseHeroVideo() {
        try {
          video.pause();
        } catch (err) {}
      }
      function playSlowHeroVideo() {
        try {
          video.playbackRate = 0.4;
        } catch (err) {}
        var playPromise = video.play();
        if (playPromise && typeof playPromise.catch === 'function') {
          playPromise.catch(function () {});
        }
      }
      if (heroReduceMotion) {
        pauseHeroVideo();
        video.removeAttribute('autoplay');
        return;
      }
      playSlowHeroVideo();
      video.addEventListener('loadedmetadata', playSlowHeroVideo);
      video.addEventListener('play', function () {
        if (video.playbackRate !== 0.4) {
          try {
            video.playbackRate = 0.4;
          } catch (err) {}
        }
      });
      if (window.matchMedia) {
        var motionQuery = window.matchMedia('(prefers-reduced-motion: reduce)');
        var onMotionChange = function (event) {
          if (event.matches) {
            pauseHeroVideo();
          } else {
            playSlowHeroVideo();
          }
        };
        if (typeof motionQuery.addEventListener === 'function') {
          motionQuery.addEventListener('change', onMotionChange);
        } else if (typeof motionQuery.addListener === 'function') {
          motionQuery.addListener(onMotionChange);
        }
      }
    })();
    if (!document.documentElement.classList.contains('has-intro')) {
    requestAnimationFrame(function () {
        requestAnimationFrame(activateHeroMotion);
      });
    }
  }

  (function initPageIntro() {
    var html = document.documentElement;
    var intro = document.querySelector('.ap-intro');
    // Never leave overflow:hidden stuck if the intro node is missing.
    if (!html.classList.contains('has-intro')) return;
    if (!intro) {
      html.classList.remove('has-intro');
      return;
    }
    var done = false;
    function finish() {
      if (done) return;
      done = true;
      html.classList.remove('has-intro');
      try { sessionStorage.setItem('ap-intro', '1'); } catch (err) {}
      if (intro.parentNode) intro.parentNode.removeChild(intro);
      requestAnimationFrame(function () {
        requestAnimationFrame(activateHeroMotion);
      });
    }
    var right = intro.querySelector('.ap-intro__panel--right');
    if (right) right.addEventListener('animationend', finish);
    window.setTimeout(finish, 1200);
  })();

  var serviceMap = document.querySelector('.atlas-service-map');
  if (serviceMap && window.matchMedia && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    serviceMap.classList.add('lsa-motion');
  }

  var inViewSections = document.querySelectorAll('[data-inview-section]');
  if ('IntersectionObserver' in window) {
    var revealObserver = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (!entry.isIntersecting) return;
          var section = entry.target;
          section.classList.add('is-active');
          section.querySelectorAll('[data-reveal]').forEach(function (node) {
            var delay = parseFloat(node.getAttribute('data-delay') || '0');
            if (delay > 0) node.style.transitionDelay = delay + 's';
            node.classList.add('is-visible');
          });
          animateImpactCounts(section);
          revealObserver.unobserve(section);
        });
      },
      { threshold: 0, rootMargin: '0px 0px -40px 0px' }
    );
    inViewSections.forEach(function (section) {
      revealObserver.observe(section);
    });
  } else {
    inViewSections.forEach(function (section) {
      section.classList.add('is-active');
      section.querySelectorAll('[data-reveal]').forEach(function (node) {
        node.classList.add('is-visible');
      });
      animateImpactCounts(section);
    });
  }

  function initProcessTimeline() {
    var root = document.querySelector('[data-process-timeline]');
    if (!root) return;

    var spine = root.querySelector('.hp-process__spine');
    var fill = root.querySelector('.hp-process__spine-fill');
    var steps = Array.prototype.slice.call(root.querySelectorAll('.hp-process__step'));
    var nodes = steps.map(function (step) {
      return step.querySelector('.hp-process__node');
    });
    if (!spine || !fill || !steps.length) return;

    var reduceMotion =
      window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var ticking = false;

    function clamp(n, min, max) {
      return Math.max(min, Math.min(max, n));
    }

    function markerY() {
      return window.innerHeight * 0.42;
    }

    function setFill(progress) {
      fill.style.transform = 'scaleY(' + clamp(progress, 0, 1) + ')';
    }

    function setStepState(activeIndex, progress) {
      steps.forEach(function (step, i) {
        var passed = progress >= 1 ? true : i < activeIndex;
        var active = progress >= 1 ? i === steps.length - 1 : i === activeIndex;
        step.classList.toggle('is-passed', passed);
        step.classList.toggle('is-active', active);
        if (active) step.setAttribute('aria-current', 'step');
        else step.removeAttribute('aria-current');
      });
    }

    function update() {
      ticking = false;
      if (reduceMotion) {
        setFill(1);
        setStepState(steps.length - 1, 1);
        return;
      }

      var spineRect = spine.getBoundingClientRect();
      var marker = markerY();
      var progress =
        spineRect.height <= 0 ? 0 : (marker - spineRect.top) / spineRect.height;
      progress = clamp(progress, 0, 1);
      setFill(progress);

      var fillY = spineRect.top + progress * spineRect.height;
      var activeIndex = 0;
      nodes.forEach(function (node, i) {
        if (!node) return;
        var rect = node.getBoundingClientRect();
        var center = rect.top + rect.height / 2;
        if (center <= fillY + 10) activeIndex = i;
      });
      if (progress <= 0.02) activeIndex = 0;
      if (progress >= 0.98) activeIndex = steps.length - 1;
      setStepState(activeIndex, progress);
    }

    function requestUpdate() {
      if (ticking) return;
      ticking = true;
      window.requestAnimationFrame(update);
    }

    function activateStep(step) {
      var node = step.querySelector('.hp-process__node');
      if (!node) return;
      var rect = node.getBoundingClientRect();
      var delta = rect.top + rect.height / 2 - markerY();
      window.scrollBy({
        top: delta,
        behavior: reduceMotion ? 'auto' : 'smooth'
      });
    }

    steps.forEach(function (step) {
      step.setAttribute('tabindex', '0');
      step.addEventListener('click', function (e) {
        if (e.target && e.target.closest && e.target.closest('a')) return;
        activateStep(step);
      });
      step.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter' && e.key !== ' ') return;
        e.preventDefault();
        activateStep(step);
      });
    });

    window.addEventListener('scroll', requestUpdate, { passive: true });
    window.addEventListener('resize', requestUpdate);
    requestUpdate();
  }

  initProcessTimeline();

  function animateImpactCounts(section) {
    if (!section || !section.classList.contains('hp-impact')) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    var nums = section.querySelectorAll('.hp-impact__num[data-count]');
    nums.forEach(function (el, index) {
      var target = parseInt(el.getAttribute('data-count'), 10);
      if (!target) return;
      var duration = 900;
      var start = null;
      function tick(timestamp) {
        if (start === null) start = timestamp;
        var progress = Math.min(1, (timestamp - start) / duration);
        var eased = 1 - Math.pow(1 - progress, 3);
        el.textContent = String(Math.round(target * eased));
        if (progress < 1) {
          window.requestAnimationFrame(tick);
        } else {
          el.textContent = String(target);
        }
      }
      window.setTimeout(function () {
        window.requestAnimationFrame(tick);
      }, index * 90);
    });
  }

  document.querySelectorAll('[data-filter-group]').forEach(function (filterGroup) {
    var container =
      filterGroup.closest('.wd-container, .container, .wd-section, .cc-section, section') ||
      filterGroup.parentElement;
    var projectGrid = container && container.querySelector('[data-project-grid]');
    if (!projectGrid) return;

    filterGroup.addEventListener('click', function (e) {
      var btn = e.target && e.target.closest && e.target.closest('[data-filter]');
      if (!btn) return;
      var value = btn.getAttribute('data-filter') || 'All';

      filterGroup.querySelectorAll('[data-filter]').forEach(function (b) {
        b.classList.toggle('is-active', b === btn);
      });

      projectGrid.querySelectorAll('[data-tag]').forEach(function (card) {
        var tag = card.getAttribute('data-tag') || '';
        var show = value === 'All' || tag === value;
        card.hidden = !show;
        card.style.display = show ? '' : 'none';
      });
    });
  });

  var fallbackSrc =
    'https://images.unsplash.com/photo-1460925895917-afdab827c52f?crop=entropy&cs=tinysrgb&fit=max&fm=jpg&q=80&w=1200';
  document.querySelectorAll('img[data-img-fallback]').forEach(function (img) {
    img.addEventListener('error', function onErr() {
      if (img.dataset.fallbackApplied === '1') return;
      img.dataset.fallbackApplied = '1';
      img.src = fallbackSrc;
    });
  });

  // Google reviews: 3-column sliding carousel (shared/sections/_google-reviews.html).
  document.querySelectorAll('[data-grev-slider]').forEach(function (root) {
    var track = root.querySelector('[data-grev-track]');
    var prevBtn = root.querySelector('[data-grev-prev]');
    var nextBtn = root.querySelector('[data-grev-next]');
    var dotsHost = root.querySelector('[data-grev-dots]');
    var controls = root.querySelector('[data-grev-controls]');
    if (!track || !prevBtn || !nextBtn || !dotsHost) return;

    var slides = track.querySelectorAll('.grev-slide');
    var n = slides.length;
    if (n < 1) return;

    var desktopPerView = parseInt(root.getAttribute('data-grev-per-view'), 10) || 3;
    var index = 0;
    var autoplayMs = 6500;
    var timer = null;
    var reduceMotion =
      window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    function getPerView() {
      if (window.matchMedia('(max-width: 520px)').matches) return 1;
      if (window.matchMedia('(max-width: 768px)').matches) return Math.min(2, desktopPerView);
      return desktopPerView;
    }

    function maxIndex() {
      return Math.max(0, n - getPerView());
    }

    function gapPx() {
      var g = parseFloat(getComputedStyle(track).gap);
      return isNaN(g) ? 14 : g;
    }

    function stepPx() {
      var slide = slides[0];
      if (!slide) return 0;
      return slide.getBoundingClientRect().width + gapPx();
    }

    function setTransform() {
      track.style.transform = 'translate3d(-' + index * stepPx() + 'px, 0, 0)';
    }

    function syncDots() {
      dotsHost.querySelectorAll('button').forEach(function (dot, i) {
        dot.classList.toggle('is-active', i === index);
        dot.setAttribute('aria-current', i === index ? 'true' : 'false');
      });
    }

    function syncControls() {
      var canSlide = maxIndex() > 0;
      root.classList.toggle('grev-slider--static', !canSlide);
      if (controls) controls.hidden = !canSlide;
      prevBtn.disabled = !canSlide || index <= 0;
      nextBtn.disabled = !canSlide || index >= maxIndex();
    }

    function go(delta) {
      index = Math.max(0, Math.min(maxIndex(), index + delta));
      setTransform();
      syncDots();
      syncControls();
    }

    function goTo(i) {
      index = Math.max(0, Math.min(maxIndex(), i));
      setTransform();
      syncDots();
      syncControls();
    }

    function rebuildDots() {
      dotsHost.innerHTML = '';
      var pages = maxIndex() + 1;
      for (var d = 0; d < pages; d++) {
        (function (i) {
          var dot = document.createElement('button');
          dot.type = 'button';
          dot.className = 'grev-slider__dot';
          dot.setAttribute('aria-label', 'Go to review group ' + (i + 1) + ' of ' + pages);
          dot.addEventListener('click', function () {
            goTo(i);
            startAutoplay();
          });
          dotsHost.appendChild(dot);
        })(d);
      }
    }

    function layout() {
      var pv = getPerView();
      root.style.setProperty('--grev-per-view', String(pv));
      var gap = gapPx();
      var basis = 'calc((100% - ' + (pv - 1) * gap + 'px) / ' + pv + ')';
      slides.forEach(function (slide) {
        slide.style.flex = '0 0 ' + basis;
      });
      index = Math.min(index, maxIndex());
      rebuildDots();
      setTransform();
      syncDots();
      syncControls();
    }

    function startAutoplay() {
      if (reduceMotion || maxIndex() < 1) return;
      stopAutoplay();
      timer = window.setInterval(function () {
        if (index >= maxIndex()) index = 0;
        else go(1);
      }, autoplayMs);
    }

    function stopAutoplay() {
      if (timer) {
        window.clearInterval(timer);
        timer = null;
      }
    }

    track.style.display = 'flex';

    prevBtn.addEventListener('click', function () {
      go(-1);
      startAutoplay();
    });
    nextBtn.addEventListener('click', function () {
      go(1);
      startAutoplay();
    });

    root.addEventListener('mouseenter', stopAutoplay);
    root.addEventListener('mouseleave', startAutoplay);
    root.addEventListener('focusin', stopAutoplay);
    root.addEventListener('focusout', function (e) {
      if (!root.contains(e.relatedTarget)) startAutoplay();
    });

    document.addEventListener('visibilitychange', function () {
      if (document.hidden) stopAutoplay();
      else startAutoplay();
    });

    var resizeTimer;
    window.addEventListener('resize', function () {
      window.clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(layout, 120);
    });

    layout();
    startAutoplay();
  });

  // Custom Systems: immersive hero entrance + screenshot lightbox
  var csHero = document.querySelector('[data-cs-hero]');
  if (csHero) {
    requestAnimationFrame(function () {
      csHero.classList.add('is-active');
    });
  }

  (function initCustomSystemsFilters() {
    var listing = document.querySelector('.cs-listing');
    if (!listing) return;
    var filterBar = listing.querySelector('[data-cs-filters]');
    var status = listing.querySelector('[data-cs-filter-status]');
    var buttons = filterBar ? Array.prototype.slice.call(filterBar.querySelectorAll('[data-cs-filter]')) : [];
    var cards = Array.prototype.slice.call(listing.querySelectorAll('[data-cs-filter-card]'));
    if (!filterBar || !buttons.length || !cards.length) return;

    function showSystems(filter) {
      var visible = 0;
      cards.forEach(function (card) {
        var matches = filter === 'all' || card.getAttribute('data-cs-category') === filter;
        card.hidden = !matches;
        card.classList.remove('is-filter-entering');
        if (!matches) return;
        card.style.animationDelay = (visible * 45) + 'ms';
        visible += 1;
        window.requestAnimationFrame(function () {
          card.classList.add('is-filter-entering');
        });
      });

      buttons.forEach(function (button) {
        var active = button.getAttribute('data-cs-filter') === filter;
        button.classList.toggle('is-active', active);
        button.setAttribute('aria-pressed', active ? 'true' : 'false');
      });

      if (status) {
        status.textContent = filter === 'all'
          ? 'Showing all ' + visible + ' systems.'
          : 'Showing ' + visible + ' ' + (visible === 1 ? 'system' : 'systems') + '.';
      }
    }

    cards.forEach(function (card) {
      card.addEventListener('animationend', function (event) {
        if (event.animationName !== 'cs-filter-pop') return;
        card.classList.remove('is-filter-entering');
        card.style.animationDelay = '';
      });
    });

    buttons.forEach(function (button) {
      button.addEventListener('click', function () {
        showSystems(button.getAttribute('data-cs-filter') || 'all');
      });
    });

    filterBar.hidden = false;
    if (status) status.hidden = false;
    if (status) status.textContent = 'Showing all ' + cards.length + ' systems.';
  })();

  var lightboxRoot = document.querySelector('[data-cs-lightbox]');
  if (lightboxRoot) {
    var lightboxImg = lightboxRoot.querySelector('[data-cs-lightbox-img]');
    var lightboxCaption = lightboxRoot.querySelector('[data-cs-lightbox-caption]');
    var lightboxCount = lightboxRoot.querySelector('[data-cs-lightbox-count]');
    var closeBtn = lightboxRoot.querySelector('[data-cs-lightbox-close]');
    var prevBtn = lightboxRoot.querySelector('[data-cs-lightbox-prev]');
    var nextBtn = lightboxRoot.querySelector('[data-cs-lightbox-next]');
    var lightboxSlides = [];
    document.querySelectorAll('[data-cs-lightbox-trigger]').forEach(function (trigger) {
      var src = trigger.getAttribute('href') || trigger.getAttribute('data-src') || '';
      if (!src) return;
      lightboxSlides.push({
        src: src,
        caption: trigger.getAttribute('data-caption') || '',
        trigger: trigger
      });
    });
    var lightboxGallery = lightboxSlides.length > 1;
    var lightboxIndex = -1;
    var lightboxTrigger = null;
    var lightboxIgnoreClick = false;
    var lightboxTouch = null;

    function setLightboxChrome(show) {
      [prevBtn, nextBtn, lightboxCount].forEach(function (el) {
        if (!el) return;
        if (show) el.removeAttribute('hidden');
        else el.setAttribute('hidden', '');
      });
      lightboxRoot.classList.toggle('is-gallery', !!show);
    }

    function paintLightbox(index) {
      if (!lightboxSlides.length || !lightboxImg) return false;
      var total = lightboxSlides.length;
      var nextIndex = ((index % total) + total) % total;
      var slide = lightboxSlides[nextIndex];
      if (!slide || !slide.src) return false;
      lightboxIndex = nextIndex;
      lightboxImg.src = slide.src;
      lightboxImg.alt = slide.caption || 'System screenshot';
      if (lightboxCaption) lightboxCaption.textContent = slide.caption || '';
      if (lightboxCount) {
        lightboxCount.textContent = lightboxGallery ? (nextIndex + 1) + ' of ' + total : '';
      }
      return true;
    }

    var openLightbox = function (index, trigger) {
      if (!paintLightbox(index)) return;
      var wasOpen = lightboxRoot.classList.contains('is-open');
      if (!wasOpen) lightboxTrigger = trigger || (lightboxSlides[lightboxIndex] && lightboxSlides[lightboxIndex].trigger) || null;
      setLightboxChrome(lightboxGallery);
      lightboxRoot.classList.add('is-open');
      lightboxRoot.setAttribute('aria-hidden', 'false');
      document.body.classList.add('cs-lightbox-open');
      if (!wasOpen) {
        window.requestAnimationFrame(function () {
          if (closeBtn && lightboxRoot.classList.contains('is-open')) closeBtn.focus();
        });
      }
    };

    var stepLightbox = function (delta) {
      if (!lightboxGallery || lightboxIndex < 0) return;
      paintLightbox(lightboxIndex + delta);
    };

    var closeLightbox = function () {
      if (!lightboxRoot.classList.contains('is-open')) return;
      lightboxRoot.classList.remove('is-open');
      lightboxRoot.setAttribute('aria-hidden', 'true');
      document.body.classList.remove('cs-lightbox-open');
      lightboxTouch = null;
      if (lightboxImg) lightboxImg.removeAttribute('src');
      if (lightboxCount) lightboxCount.textContent = '';
      var trigger = lightboxTrigger;
      lightboxTrigger = null;
      lightboxIndex = -1;
      window.requestAnimationFrame(function () {
        if (!trigger || typeof trigger.focus !== 'function' || !document.contains(trigger)) return;
        try {
          trigger.focus({ preventScroll: true });
        } catch (err) {
          trigger.focus();
        }
      });
    };

    lightboxSlides.forEach(function (slide, index) {
      slide.trigger.addEventListener('click', function (e) {
        e.preventDefault();
        openLightbox(index, slide.trigger);
      });
    });

    if (closeBtn) closeBtn.addEventListener('click', closeLightbox);
    if (prevBtn) prevBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      stepLightbox(-1);
    });
    if (nextBtn) nextBtn.addEventListener('click', function (e) {
      e.stopPropagation();
      stepLightbox(1);
    });
    lightboxRoot.addEventListener('click', function (e) {
      if (lightboxIgnoreClick) {
        lightboxIgnoreClick = false;
        return;
      }
      if (e.target === lightboxRoot) closeLightbox();
    });
    lightboxRoot.addEventListener('touchstart', function (e) {
      if (!lightboxGallery || !lightboxRoot.classList.contains('is-open')) return;
      if (!e.touches || e.touches.length !== 1) return;
      if (e.target && e.target.closest && e.target.closest('button')) return;
      lightboxTouch = { x: e.touches[0].clientX, y: e.touches[0].clientY };
    }, { passive: true });
    lightboxRoot.addEventListener('touchend', function (e) {
      if (!lightboxTouch) return;
      var start = lightboxTouch;
      lightboxTouch = null;
      var touch = e.changedTouches && e.changedTouches[0];
      if (!touch || !lightboxRoot.classList.contains('is-open')) return;
      var dx = touch.clientX - start.x;
      var dy = touch.clientY - start.y;
      if (Math.abs(dx) < 48 || Math.abs(dx) <= Math.abs(dy)) return;
      lightboxIgnoreClick = true;
      window.setTimeout(function () { lightboxIgnoreClick = false; }, 400);
      stepLightbox(dx < 0 ? 1 : -1);
    }, { passive: true });
    lightboxRoot.addEventListener('touchcancel', function () {
      lightboxTouch = null;
    });
    document.addEventListener('keydown', function (e) {
      if (!lightboxRoot.classList.contains('is-open')) return;
      if (e.key === 'Escape') {
        e.preventDefault();
        closeLightbox();
        return;
      }
      if (!lightboxGallery || e.altKey || e.ctrlKey || e.metaKey) return;
      if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        e.preventDefault();
        e.stopPropagation();
        stepLightbox(e.key === 'ArrowLeft' ? -1 : 1);
      }
    }, true);
  }

  (function initIndustryModal() {
    var modal = document.querySelector('[data-industry-modal]');
    if (!modal) return;
    var shots = Array.prototype.slice.call(document.querySelectorAll('[data-industry-shot]'));
    if (!shots.length) return;
    var dialog = modal.querySelector('.ap-shot-modal__dialog');
    var img = modal.querySelector('[data-industry-modal-img]');
    var title = modal.querySelector('[data-industry-modal-title]');
    var count = modal.querySelector('[data-industry-modal-count]');
    var closeButtons = modal.querySelectorAll('[data-industry-modal-close]');
    var prevBtn = modal.querySelector('[data-industry-modal-prev]');
    var nextBtn = modal.querySelector('[data-industry-modal-next]');
    var index = 0;
    var lastTrigger = null;

    document.body.appendChild(modal);

    function paint(next) {
      var total = shots.length;
      index = ((next % total) + total) % total;
      var shot = shots[index];
      var src = shot.getAttribute('href') || '';
      var caption = shot.getAttribute('data-caption') || 'Industry';
      if (img) {
        img.src = src;
        img.alt = caption;
      }
      if (title) title.textContent = caption;
      if (count) count.textContent = (index + 1) + ' of ' + total;
    }

    function open(i, trigger) {
      lastTrigger = trigger || shots[i] || null;
      paint(i);
      modal.hidden = false;
      modal.classList.add('is-open');
      document.body.classList.add('ap-shot-modal-open');
      var closeBtn = modal.querySelector('.ap-shot-modal__close');
      if (closeBtn) closeBtn.focus();
    }

    function close() {
      if (modal.hidden) return;
      modal.classList.remove('is-open');
      modal.hidden = true;
      document.body.classList.remove('ap-shot-modal-open');
      if (img) img.removeAttribute('src');
      var trigger = lastTrigger;
      lastTrigger = null;
      if (trigger && typeof trigger.focus === 'function') trigger.focus();
    }

    shots.forEach(function (shot, i) {
      shot.addEventListener('click', function (e) {
        e.preventDefault();
        open(i, shot);
      });
    });
    closeButtons.forEach(function (btn) {
      btn.addEventListener('click', close);
    });
    if (img) img.addEventListener('click', close);
    if (prevBtn) prevBtn.addEventListener('click', function () { paint(index - 1); });
    if (nextBtn) nextBtn.addEventListener('click', function () { paint(index + 1); });
    document.addEventListener('keydown', function (e) {
      if (modal.hidden) return;
      if (e.key === 'Escape') {
        e.preventDefault();
        close();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        paint(index - 1);
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        paint(index + 1);
      } else if (e.key === 'Tab' && dialog) {
        var focusable = dialog.querySelectorAll('button');
        if (!focusable.length) return;
        var first = focusable[0];
        var last = focusable[focusable.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    });
  })();

  var csDetail = document.querySelector('.cs-detail');
  if (csDetail) {
    var csReduceMotion =
      window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    function plainText(node) {
      return (node && node.textContent ? node.textContent : '').replace(/\s+/g, ' ').trim();
    }

    function sectionVisible(section) {
      if (!section || !section.id || section.getClientRects().length === 0) return false;
      var style = window.getComputedStyle(section);
      return style.display !== 'none' && style.visibility !== 'hidden';
    }

    function sectionKicker(section) {
      var kickers = section.querySelectorAll('.cs-kicker, .cs-detail-hero__meta');
      var i;
      for (i = 0; i < kickers.length; i++) {
        if (kickers[i].closest('.cs-feature')) continue;
        var text = plainText(kickers[i]);
        if (text) return text;
      }
      return '';
    }

    function chapterName(section) {
      var head = section.querySelector('.cs-section__head h1, .cs-section__head h2, .cs-section__head h3');
      var headText = plainText(head);
      if (headText) return headText;
      var headings = section.querySelectorAll('h1, h2, h3');
      var i;
      for (i = 0; i < headings.length; i++) {
        if (headings[i].closest('.cs-feature')) continue;
        var headingText = plainText(headings[i]);
        if (headingText) return headingText;
      }
      var kicker = sectionKicker(section);
      if (kicker) return kicker;
      if (headings.length) return plainText(headings[0]);
      return '';
    }

    var chapterNodes = csDetail.querySelectorAll(
      '#cs-hero, #cs-challenge, #cs-platform, #cs-features, #cs-shots, #cs-result, #cs-video, #cs-built, #cs-cta'
    );
    var chapters = [];
    var usedNames = {};
    Array.prototype.forEach.call(chapterNodes, function (section) {
      if (!sectionVisible(section)) return;
      var name = chapterName(section);
      if (!name) return;
      var key = name.toLowerCase();
      if (usedNames[key]) {
        var kicker = sectionKicker(section);
        if (kicker && !usedNames[kicker.toLowerCase()]) name = kicker;
      }
      usedNames[name.toLowerCase()] = true;
      chapters.push({ el: section, id: section.id, name: name });
    });

    var setCurrent = function () {};
    if (chapters.length) {
      var chapterNav = document.createElement('nav');
      chapterNav.className = 'cs-chapters';
      chapterNav.setAttribute('aria-label', 'On this page');
      chapterNav.setAttribute('data-cs-chapters', '');
      var chapterList = document.createElement('ol');
      chapterList.className = 'cs-chapters__rail';

      var chapterCurrent = document.createElement('p');
      chapterCurrent.className = 'cs-chapters__current';
      chapterCurrent.setAttribute('aria-hidden', 'true');

      setCurrent = function (id) {
        var currentIndex = 0;
        chapters.forEach(function (chapter, index) {
          if (chapter.id === id) currentIndex = index;
        });
        chapters.forEach(function (chapter, index) {
          var current = index === currentIndex;
          chapter.link.classList.toggle('is-current', current);
          chapter.link.classList.toggle('is-complete', index < currentIndex);
          if (current) chapter.link.setAttribute('aria-current', 'true');
          else chapter.link.removeAttribute('aria-current');
        });
        chapterCurrent.textContent = chapters[currentIndex] ? chapters[currentIndex].name : '';
      };

      chapters.forEach(function (chapter) {
        var item = document.createElement('li');
        item.className = 'cs-chapters__item';
        var link = document.createElement('a');
        link.className = 'cs-chapters__link';
        link.href = '#' + chapter.id;
        var mark = document.createElement('span');
        mark.className = 'cs-chapters__mark';
        mark.setAttribute('aria-hidden', 'true');
        var label = document.createElement('span');
        label.className = 'cs-chapters__label';
        label.textContent = chapter.name;
        link.appendChild(mark);
        link.appendChild(label);
        link.addEventListener('click', function (event) {
          event.preventDefault();
          chapter.el.scrollIntoView({
            behavior: csReduceMotion ? 'auto' : 'smooth',
            block: 'start'
          });
          if (window.history && history.replaceState) {
            history.replaceState(null, '', '#' + chapter.id);
          }
          setCurrent(chapter.id);
        });
        item.appendChild(link);
        chapter.link = link;
        chapterList.appendChild(item);
      });

      chapterNav.appendChild(chapterList);
      chapterNav.appendChild(chapterCurrent);
      csDetail.appendChild(chapterNav);
    }

    function visibleChapter(id) {
      var section = csDetail.querySelector('#' + id);
      return sectionVisible(section) ? section : null;
    }

    var journeyOrder = [
      'cs-hero',
      'cs-challenge',
      'cs-platform',
      'cs-features',
      'cs-shots',
      'cs-result',
      'cs-video',
      'cs-built',
      'cs-cta'
    ];
    var journeySections = [];
    journeyOrder.forEach(function (id) {
      var section = visibleChapter(id);
      if (section) journeySections.push(section);
    });

    function nextJourneySection(section) {
      var index = journeySections.indexOf(section);
      if (index < 0) return null;
      return journeySections[index + 1] || null;
    }

    var journeySeams = [];
    function addJourneySeam(start, end, kind) {
      if (!start || !end || nextJourneySection(start) !== end) return;
      journeySeams.push({ start: start, end: end, kind: kind });
    }

    var featuresSection = visibleChapter('cs-features');
    var shotsSection = visibleChapter('cs-shots');
    var ctaSection = visibleChapter('cs-cta');
    addJourneySeam(visibleChapter('cs-hero'), visibleChapter('cs-challenge'), 'hero-challenge');
    if (featuresSection) addJourneySeam(visibleChapter('cs-platform'), featuresSection, 'platform-evidence');
    else addJourneySeam(visibleChapter('cs-platform'), shotsSection, 'platform-evidence');
    addJourneySeam(featuresSection, shotsSection, 'features-shots');
    if (ctaSection) {
      var ctaIndex = journeySections.indexOf(ctaSection);
      if (ctaIndex > 0) addJourneySeam(journeySections[ctaIndex - 1], ctaSection, 'toward-cta');
    }

    function makeSpine(attrName) {
      var spine = document.createElement('div');
      spine.className = 'cs-bridge';
      spine.setAttribute(attrName, '');
      spine.setAttribute('aria-hidden', 'true');
      var svgNS = 'http://www.w3.org/2000/svg';
      var bridgeSvg = document.createElementNS(svgNS, 'svg');
      bridgeSvg.setAttribute('viewBox', '0 0 12 100');
      bridgeSvg.setAttribute('preserveAspectRatio', 'none');
      bridgeSvg.setAttribute('aria-hidden', 'true');
      ['cs-bridge__track', 'cs-bridge__fill'].forEach(function (className) {
        var path = document.createElementNS(svgNS, 'path');
        path.setAttribute('class', className);
        path.setAttribute('d', 'M6 0 V100');
        path.setAttribute('pathLength', '1');
        path.setAttribute('fill', 'none');
        bridgeSvg.appendChild(path);
      });
      var bridgeStart = document.createElement('span');
      bridgeStart.className = 'cs-bridge__node cs-bridge__node--start';
      var bridgeEnd = document.createElement('span');
      bridgeEnd.className = 'cs-bridge__node cs-bridge__node--end';
      spine.appendChild(bridgeStart);
      spine.appendChild(bridgeSvg);
      spine.appendChild(bridgeEnd);
      if (csReduceMotion) {
        spine.style.setProperty('--cs-bridge-p', '1');
        spine.classList.add('is-complete');
      }
      csDetail.appendChild(spine);
      return spine;
    }

    var spines = [];
    var bridgeChallenge = visibleChapter('cs-challenge');
    var bridgePlatform = visibleChapter('cs-platform');
    if (bridgeChallenge && bridgePlatform) {
      spines.push({
        el: makeSpine('data-cs-bridge'),
        start: bridgeChallenge,
        end: bridgePlatform
      });
    }
    journeySeams.forEach(function (seam) {
      var spine = makeSpine('data-cs-journey');
      spine.setAttribute('data-cs-journey-kind', seam.kind);
      spines.push({ el: spine, start: seam.start, end: seam.end });
    });

    function placeSpine(spine) {
      var rootRect = csDetail.getBoundingClientRect();
      var startRect = spine.start.getBoundingClientRect();
      var endRect = spine.end.getBoundingClientRect();
      var start = startRect.top - rootRect.top + startRect.height * 0.58;
      var end = endRect.top - rootRect.top + Math.min(72, endRect.height * 0.22);
      spine.el.style.top = start + 'px';
      spine.el.style.height = Math.max(40, end - start) + 'px';
      var container = spine.start.querySelector('.cs-container') || spine.start;
      var gutter = container.getBoundingClientRect().left - rootRect.left;
      spine.el.style.left = Math.max(0, gutter - 16) + 'px';
    }

    function spineProgress(spine) {
      var readLine = window.innerHeight * 0.36;
      var start = spine.start.getBoundingClientRect().top;
      var end = spine.end.getBoundingClientRect().top;
      var span = end - start;
      if (!span) return start <= readLine ? 1 : 0;
      var progress = (readLine - start) / span;
      if (progress < 0) return 0;
      if (progress > 1) return 1;
      return progress;
    }

    function currentChapterId() {
      if (!chapters.length) return '';
      var marker = Math.min(window.innerHeight * 0.32, 240);
      var id = chapters[0].id;
      var atEnd = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
      if (atEnd) return chapters[chapters.length - 1].id;
      chapters.forEach(function (chapter) {
        if (chapter.el.getBoundingClientRect().top <= marker) id = chapter.id;
      });
      return id;
    }

    var caseStudyTick = false;
    function updateCaseStudy() {
      caseStudyTick = false;
      if (chapters.length) setCurrent(currentChapterId());
      if (!spines.length) return;
      spines.forEach(function (spine) {
        placeSpine(spine);
        if (csReduceMotion) {
          spine.el.style.setProperty('--cs-bridge-p', '1');
          spine.el.classList.add('is-complete');
          return;
        }
        var progress = spineProgress(spine);
        spine.el.style.setProperty('--cs-bridge-p', String(progress));
        spine.el.classList.toggle('is-complete', progress >= 0.98);
      });
    }

    function requestCaseStudyUpdate() {
      if (caseStudyTick) return;
      caseStudyTick = true;
      window.requestAnimationFrame(updateCaseStudy);
    }

    window.addEventListener('scroll', requestCaseStudyUpdate, { passive: true });
    window.addEventListener('resize', requestCaseStudyUpdate);
    if (window.ResizeObserver) {
      var caseStudyResize = new ResizeObserver(requestCaseStudyUpdate);
      caseStudyResize.observe(csDetail);
    }
    updateCaseStudy();
  }

  document.querySelectorAll('[data-cs-video-player]').forEach(function (player) {
    var video = player.querySelector('video');
    var toggle = player.querySelector('[data-cs-video-toggle]');
    var fill = player.querySelector('[data-cs-video-progress]');
    var track = player.querySelector('[data-cs-video-progress-track]');

    function setPlaying(playing) {
      player.classList.toggle('is-playing', playing);
      if (playing) player.classList.add('has-started');
      if (toggle) {
        toggle.setAttribute('aria-label', playing ? 'Pause video' : 'Play video');
        if (playing && document.activeElement === toggle) {
          toggle.blur();
        }
      }
    }

    if (!video) {
      player.setAttribute('tabindex', '0');
      function togglePosterPlayback() {
        setPlaying(!player.classList.contains('is-playing'));
      }
      if (toggle) {
        toggle.addEventListener('click', function (e) {
          e.stopPropagation();
          togglePosterPlayback();
        });
      }
      player.addEventListener('click', function (e) {
        if (e.target.closest('[data-cs-video-progress-track]')) return;
        if (e.target.closest('[data-cs-video-toggle]')) return;
        togglePosterPlayback();
      });
      player.addEventListener('keydown', function (e) {
        if (e.key === ' ' || e.key === 'Enter') {
          e.preventDefault();
          togglePosterPlayback();
        }
      });
      return;
    }

    video.controls = false;
    video.removeAttribute('controls');
    player.setAttribute('tabindex', '0');

    function togglePlayback() {
      if (video.paused) {
        setPlaying(true);
        var playPromise = video.play();
        if (playPromise && typeof playPromise.catch === 'function') {
          playPromise.catch(function () {
            setPlaying(false);
          });
        }
      } else {
        setPlaying(false);
        video.pause();
      }
    }

    function updateProgress() {
      if (!fill || !video.duration) return;
      fill.style.width = (Math.max(0, Math.min(1, video.currentTime / video.duration)) * 100) + '%';
    }

    function seekFromClientX(clientX) {
      if (!track || !video.duration) return;
      var rect = track.getBoundingClientRect();
      var ratio = rect.width ? (clientX - rect.left) / rect.width : 0;
      video.currentTime = Math.max(0, Math.min(1, ratio)) * video.duration;
      updateProgress();
    }

    if (toggle) {
      toggle.addEventListener('click', function (e) {
        e.stopPropagation();
        togglePlayback();
      });
    }

    player.addEventListener('click', function (e) {
      if (e.target.closest('[data-cs-video-progress-track]')) return;
      if (e.target.closest('[data-cs-video-toggle]')) return;
      togglePlayback();
    });

    player.addEventListener('keydown', function (e) {
      if (e.key === ' ' || e.key === 'Enter') {
        if (e.target === track) return;
        e.preventDefault();
        togglePlayback();
      } else if (e.key === 'ArrowRight' && video.duration) {
        e.preventDefault();
        video.currentTime = Math.min(video.duration, video.currentTime + 5);
        updateProgress();
      } else if (e.key === 'ArrowLeft' && video.duration) {
        e.preventDefault();
        video.currentTime = Math.max(0, video.currentTime - 5);
        updateProgress();
      }
    });

    if (track) {
      track.setAttribute('role', 'slider');
      track.setAttribute('tabindex', '0');
      track.setAttribute('aria-label', 'Video progress');
      track.setAttribute('aria-valuemin', '0');
      track.setAttribute('aria-valuemax', '100');
      track.setAttribute('aria-valuenow', '0');
      track.addEventListener('click', function (e) {
        e.stopPropagation();
        seekFromClientX(e.clientX);
      });
      track.addEventListener('keydown', function (e) {
        if (!video.duration) return;
        if (e.key === 'ArrowRight') {
          e.preventDefault();
          e.stopPropagation();
          video.currentTime = Math.min(video.duration, video.currentTime + 5);
          updateProgress();
        } else if (e.key === 'ArrowLeft') {
          e.preventDefault();
          e.stopPropagation();
          video.currentTime = Math.max(0, video.currentTime - 5);
          updateProgress();
        }
      });
    }

    video.addEventListener('play', function () { setPlaying(true); });
    video.addEventListener('pause', function () { setPlaying(false); });
    video.addEventListener('ended', function () {
      setPlaying(false);
      player.classList.remove('has-started');
      if (fill) fill.style.width = '0%';
      if (track) track.setAttribute('aria-valuenow', '0');
    });
    video.addEventListener('timeupdate', function () {
      updateProgress();
      if (track && video.duration) {
        track.setAttribute(
          'aria-valuenow',
          String(Math.round((video.currentTime / video.duration) * 100))
        );
      }
    });
  });

  initAboutPage();

  function initAboutPage() {
    var page = document.querySelector('.about-page');
    if (!page) return;

    var chapters = Array.prototype.slice.call(page.querySelectorAll('[data-about-chapter]'));
    var links = Array.prototype.slice.call(page.querySelectorAll('[data-about-link]'));
    var progress = page.querySelector('[data-about-progress]');
    var bar = page.querySelector('.ap-wayfind__bar');
    var cards = Array.prototype.slice.call(page.querySelectorAll('[data-about-value]'));
    var currentId = '';
    var ratios = {};
    var journey = page.querySelector('[data-about-journey]');
    var journeyFill = page.querySelector('[data-about-journey-fill]');
    var reduceJourney = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    var labels = {
      'about-intro': 'Intro',
      'about-mission': 'Mission',
      'about-values': 'Values',
      'about-cta': 'Start'
    };

    function setActive(id) {
      if (!id || id === currentId) return;
      currentId = id;
      var index = 0;
      chapters.forEach(function (chapter, chapterIndex) {
        if (chapter.id === id) index = chapterIndex;
      });
      links.forEach(function (link, linkIndex) {
        if (link.getAttribute('data-about-link') === id) {
          link.setAttribute('aria-current', 'location');
        } else {
          link.removeAttribute('aria-current');
        }
        link.classList.toggle('is-passed', linkIndex < index);
      });
      if (!chapters.length) return;
      var amount = (index + 1) / chapters.length;
      if (progress) progress.style.transform = 'scaleX(' + amount + ')';
      if (bar) {
        bar.setAttribute('aria-valuenow', String(Math.round(amount * 100)));
        bar.setAttribute('aria-valuetext', labels[id] || '');
      }
      paintJourney(index);
    }

    function paintJourney(index) {
      chapters.forEach(function (chapter, chapterIndex) {
        chapter.classList.toggle('is-passed', chapterIndex < index);
        chapter.classList.toggle('is-current', chapterIndex === index);
      });
      if (!journeyFill) return;
      if (reduceJourney || !journey || index >= chapters.length - 1) {
        journeyFill.style.transform = 'scaleY(1)';
        return;
      }
      var railBox = journey.getBoundingClientRect();
      var chapter = chapters[index];
      var node = chapter ? chapter.querySelector('[data-about-node]') : null;
      var center = chapter ? chapter.getBoundingClientRect().top : railBox.top;
      if (node) {
        var nodeBox = node.getBoundingClientRect();
        center = nodeBox.top + nodeBox.height / 2;
      }
      var span = railBox.height <= 0 ? 0 : (center - railBox.top) / railBox.height;
      if (span < 0) span = 0;
      if (span > 1) span = 1;
      journeyFill.style.transform = 'scaleY(' + span + ')';
    }

    function selectCard(card) {
      cards.forEach(function (item) {
        var on = item === card;
        item.setAttribute('aria-pressed', on ? 'true' : 'false');
        if (on) item.setAttribute('data-active', 'true');
        else item.removeAttribute('data-active');
      });
    }

    cards.forEach(function (card, index) {
      card.addEventListener('click', function () {
        selectCard(card);
      });
      card.addEventListener('focus', function () {
        selectCard(card);
      });
      card.addEventListener('keydown', function (event) {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          selectCard(card);
          return;
        }
        var nextIndex = -1;
        if (event.key === 'ArrowRight' || event.key === 'ArrowDown') {
          nextIndex = (index + 1) % cards.length;
        } else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') {
          nextIndex = (index - 1 + cards.length) % cards.length;
        }
        if (nextIndex < 0) return;
        event.preventDefault();
        selectCard(cards[nextIndex]);
        cards[nextIndex].focus();
      });
    });

    links.forEach(function (link) {
      link.addEventListener('click', function () {
        var id = link.getAttribute('data-about-link');
        if (id) setActive(id);
      });
    });

    if (chapters.length && 'IntersectionObserver' in window) {
      var chapterObserver = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            ratios[entry.target.id] = entry.isIntersecting ? entry.intersectionRatio : 0;
          });
          var bestId = '';
          var bestRatio = 0;
          chapters.forEach(function (chapter) {
            var ratio = ratios[chapter.id] || 0;
            if (ratio > bestRatio + 0.001) {
              bestRatio = ratio;
              bestId = chapter.id;
            } else if (ratio > 0 && Math.abs(ratio - bestRatio) <= 0.001) {
              bestId = chapter.id;
            }
          });
          var atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
          if (atBottom) bestId = chapters[chapters.length - 1].id;
          if (bestId) setActive(bestId);
        },
        {
          root: null,
          rootMargin: '-12% 0px -38% 0px',
          threshold: [0, 0.15, 0.3, 0.45, 0.6, 0.75, 1]
        }
      );
      chapters.forEach(function (chapter) {
        chapterObserver.observe(chapter);
      });

      var scrollTick = false;
      window.addEventListener('scroll', function () {
        if (scrollTick) return;
        scrollTick = true;
        window.requestAnimationFrame(function () {
          scrollTick = false;
          var atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
          if (atBottom) setActive(chapters[chapters.length - 1].id);
        });
      }, { passive: true });
    }

    var initialId = chapters.length ? chapters[0].id : '';
    var hashId = (window.location.hash || '').replace('#', '');
    chapters.forEach(function (chapter) {
      if (chapter.id === hashId) initialId = hashId;
    });
    if (initialId) setActive(initialId);

    var journeyFrame = 0;
    function requestJourneyPaint() {
      if (journeyFrame) return;
      journeyFrame = window.requestAnimationFrame(function () {
        journeyFrame = 0;
        var index = 0;
        chapters.forEach(function (chapter, chapterIndex) {
          if (chapter.id === currentId) index = chapterIndex;
        });
        paintJourney(index);
      });
    }
    window.addEventListener('resize', requestJourneyPaint);
    window.addEventListener('load', requestJourneyPaint);
  }

  initHomeInteractions();
  initHomeJourney();
  initHomeSectionEnter();
  initServiceShutter();

  function initHomeInteractions() {
    initHeroPointerField();
    initServiceEngage();
    initServiceExplore();
    initWorkExplore();
    initFaqOpenClass();
  }

  function initHeroPointerField() {
    var hero = document.querySelector('.hero-afripixel[data-home-hero]');
    if (!hero || !window.matchMedia) return;

    var reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
    var fine = window.matchMedia('(hover: hover) and (pointer: fine)');
    var narrow = window.matchMedia('(max-width: 900px)');
    if (reduce.matches || !fine.matches) return;

    var svg = hero.querySelector('.hero-afripixel__network');
    var nodes = hero.querySelectorAll('.hero-afripixel__network .lsa-node');
    if (!svg || !nodes.length || !svg.getScreenCTM || !svg.createSVGPoint) return;

    var nearRadius = 170;
    var point = null;
    var frame = 0;

    function paint() {
      frame = 0;
      var i;
      if (!point || narrow.matches || reduce.matches) {
        for (i = 0; i < nodes.length; i += 1) nodes[i].classList.remove('is-near');
        return;
      }
      var ctm = svg.getScreenCTM();
      if (!ctm) return;
      var svgPoint = svg.createSVGPoint();
      svgPoint.x = point.x;
      svgPoint.y = point.y;
      var local = svgPoint.matrixTransform(ctm.inverse());
      var limit = nearRadius * nearRadius;
      for (i = 0; i < nodes.length; i += 1) {
        var node = nodes[i];
        var dx = (parseFloat(node.getAttribute('cx')) || 0) - local.x;
        var dy = (parseFloat(node.getAttribute('cy')) || 0) - local.y;
        node.classList.toggle('is-near', dx * dx + dy * dy <= limit);
      }
    }

    function requestPaint() {
      if (frame) return;
      frame = window.requestAnimationFrame(paint);
    }

    hero.addEventListener('pointermove', function (event) {
      if (event.pointerType === 'touch') return;
      point = { x: event.clientX, y: event.clientY };
      requestPaint();
    }, { passive: true });

    function clearPoint(event) {
      if (event.pointerType === 'touch') return;
      point = null;
      requestPaint();
    }

    hero.addEventListener('pointerleave', clearPoint);
    hero.addEventListener('pointercancel', clearPoint);
  }

  function initServiceEngage() {
    var targets = document.querySelectorAll(
      '.hp-services.atlas-service-map .hp-services__card, .hp-services.atlas-service-map .hp-services__all'
    );
    Array.prototype.forEach.call(targets, function (target) {
      var fromPointer = false;
      var fromFocus = false;

      function sync() {
        target.classList.toggle('is-engaged', fromPointer || fromFocus);
      }

      target.addEventListener('pointerdown', function (event) {
        if (event.pointerType === 'mouse' && event.button !== 0) return;
        fromPointer = true;
        sync();
      });
      function endPointer() {
        fromPointer = false;
        sync();
      }
      target.addEventListener('pointerup', endPointer);
      target.addEventListener('pointercancel', endPointer);
      target.addEventListener('pointerleave', endPointer);
      target.addEventListener('focus', function () {
        fromFocus = true;
        sync();
      });
      target.addEventListener('blur', function () {
        fromFocus = false;
        sync();
      });
    });
  }

  function initServiceExplore() {
    var root = document.querySelector('[data-service-explore]');
    if (!root) return;
    var buttons = root.querySelectorAll('.hp-services__expand');
    if (!buttons.length) return;

    function setOpen(button, open) {
      var card = button.closest ? button.closest('.hp-services__card') : null;
      button.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (card) card.classList.toggle('is-expanded', open);
    }

    Array.prototype.forEach.call(buttons, function (button) {
      button.addEventListener('click', function () {
        var willOpen = button.getAttribute('aria-expanded') !== 'true';
        Array.prototype.forEach.call(buttons, function (other) {
          setOpen(other, false);
        });
        if (willOpen) setOpen(button, true);
      });
    });
  }

  function initWorkExplore() {
    var root = document.querySelector('#our-work [data-work-live]');
    if (!root) return;

    var tabs = Array.prototype.slice.call(root.querySelectorAll('.hp-work__tab[data-work-live-src]'));
    var panel = root.querySelector('[data-work-live-panel]');
    var browser = root.querySelector('[data-work-live-browser]');
    var frame = root.querySelector('[data-work-live-frame]');
    var flow = root.querySelector('[data-work-live-flow]');
    var flowChat = root.querySelector('[data-work-flow-chat]');
    var flowActions = root.querySelector('[data-work-flow-actions]');
    var address = root.querySelector('[data-work-live-address]');
    var openLink = root.querySelector('[data-work-live-open]');
    var deviceBtns = Array.prototype.slice.call(root.querySelectorAll('[data-work-device-btn]'));
    if (!tabs.length || !frame) return;

    var deviceModes = {
      desktop: { width: 1280, label: 'Desktop' },
      tablet: { width: 768, label: 'Tablet' },
      mobile: { width: 390, label: 'Mobile' }
    };
    var deviceShell = root.querySelector('[data-work-device-shell]');
    var deviceViewport = root.querySelector('.hp-work__viewport');

    var flowSteps = {
      start: {
        bot: 'Karibu! I\'m the AfriPixel Flow demo assistant. How can we help your business today?',
        choices: [
          { label: 'Handle customer enquiries', next: 'enquiry' },
          { label: 'Automate bookings / leads', next: 'leads' },
          { label: 'See what Flow can do', next: 'capabilities' }
        ]
      },
      enquiry: {
        bot: 'Great — Flow can answer FAQs, qualify customers, and hand off hot leads to your team on WhatsApp.',
        choices: [
          { label: 'Show a sample reply', next: 'sample' },
          { label: 'What else can it do?', next: 'capabilities' },
          { label: 'Start over', next: 'start' }
        ]
      },
      leads: {
        bot: 'We capture name, need, and urgency in chat, then notify your sales team instantly — no missed WhatsApp leads.',
        choices: [
          { label: 'Show a sample reply', next: 'sample' },
          { label: 'See capabilities', next: 'capabilities' },
          { label: 'Start over', next: 'start' }
        ]
      },
      capabilities: {
        bot: 'AfriPixel Flow supports FAQ bots, lead capture, order updates, appointment flows, and human handoff — tailored to your business.',
        choices: [
          { label: 'Try another path', next: 'start' },
          { label: 'Talk to AfriPixel', next: 'cta' }
        ]
      },
      sample: {
        bot: '“Thanks for reaching out! Are you looking for a website, e-commerce store, or a custom system? Reply 1, 2, or 3.”',
        choices: [
          { label: 'See capabilities', next: 'capabilities' },
          { label: 'Start over', next: 'start' },
          { label: 'Talk to AfriPixel', next: 'cta' }
        ]
      },
      cta: {
        bot: 'Perfect — stay on this page and use Start Your Project, or open AfriPixel Flow when you\'re ready. No need to leave until you want to.',
        choices: [
          { label: 'Restart demo', next: 'start' }
        ]
      }
    };

    function clearDeviceFrameStyles() {
      if (deviceShell) {
        deviceShell.style.width = '';
        deviceShell.style.height = '';
      }
      if (frame) {
        frame.style.width = '';
        frame.style.height = '';
        frame.style.transform = '';
        frame.style.transformOrigin = '';
      }
    }

    function fitDeviceFrame() {
      if (!browser || !deviceShell || !deviceViewport || !frame || frame.hidden) {
        clearDeviceFrameStyles();
        return;
      }

      var mode = browser.getAttribute('data-work-device') || 'desktop';
      var meta = deviceModes[mode] || deviceModes.desktop;
      var layoutWidth = meta.width || 1280;
      var padX = mode === 'desktop' ? 0 : 24;
      var padY = mode === 'desktop' ? 0 : 36;
      var availableW = Math.max(240, deviceViewport.clientWidth - padX);
      var availableH = Math.max(240, deviceViewport.clientHeight - padY);
      var scale = Math.min(1, availableW / layoutWidth);

      deviceShell.style.width = Math.round(layoutWidth * scale) + 'px';
      deviceShell.style.height = availableH + 'px';
      frame.style.width = layoutWidth + 'px';
      frame.style.height = Math.round(availableH / scale) + 'px';
      frame.style.transformOrigin = 'top left';
      frame.style.transform = 'scale(' + scale + ')';
    }

    function setDevice(mode) {
      var next = deviceModes[mode] ? mode : 'desktop';
      if (!browser) return;

      Object.keys(deviceModes).forEach(function (key) {
        browser.classList.toggle('is-device-' + key, key === next);
      });
      browser.setAttribute('data-work-device', next);

      deviceBtns.forEach(function (btn) {
        var on = btn.getAttribute('data-work-device-btn') === next;
        btn.classList.toggle('is-active', on);
        btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      });

      // Render iframe at true device width so sites use desktop/tablet/mobile CSS,
      // then scale to fit the preview panel.
      window.requestAnimationFrame(fitDeviceFrame);
    }

    function appendFlowBubble(text, who) {
      if (!flowChat) return;
      var bubble = document.createElement('div');
      bubble.className = 'hp-work__flow-bubble hp-work__flow-bubble--' + who;
      bubble.textContent = text;
      flowChat.appendChild(bubble);
      flowChat.scrollTop = flowChat.scrollHeight;
    }

    function renderFlowStep(stepId) {
      if (!flowChat || !flowActions) return;
      var step = flowSteps[stepId] || flowSteps.start;
      appendFlowBubble(step.bot, 'bot');
      flowActions.innerHTML = '';
      (step.choices || []).forEach(function (choice) {
        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'hp-work__flow-choice';
        btn.textContent = choice.label;
        btn.addEventListener('click', function () {
          appendFlowBubble(choice.label, 'user');
          flowActions.innerHTML = '';
          window.setTimeout(function () {
            renderFlowStep(choice.next);
          }, 220);
        });
        flowActions.appendChild(btn);
      });
    }

    function startFlowDemo() {
      if (!flowChat || !flowActions) return;
      flowChat.innerHTML = '';
      flowActions.innerHTML = '';
      renderFlowStep('start');
    }

    function showEmbedMode(canEmbed) {
      if (browser) browser.classList.toggle('is-flow-mode', !canEmbed);
      if (frame) {
        frame.hidden = !canEmbed;
        frame.setAttribute('aria-hidden', canEmbed ? 'false' : 'true');
      }
      if (flow) {
        flow.hidden = !!canEmbed;
        flow.setAttribute('aria-hidden', canEmbed ? 'true' : 'false');
      }
    }

    function activateTab(tab, opts) {
      var options = opts || {};
      var src = tab.getAttribute('data-work-live-src') || '';
      var external = tab.getAttribute('data-work-live-external') || src;
      var label = tab.getAttribute('data-work-live-label') || src;
      var canEmbed = tab.getAttribute('data-work-live-embed') !== 'false';
      if (!src) return;

      tabs.forEach(function (item) {
        var on = item === tab;
        item.classList.toggle('is-active', on);
        item.setAttribute('aria-selected', on ? 'true' : 'false');
        item.setAttribute('tabindex', on ? '0' : '-1');
      });

      if (panel && tab.id) panel.setAttribute('aria-labelledby', tab.id);
      if (address) {
        address.href = external;
        address.textContent = label;
      }
      if (openLink) openLink.href = external;
      frame.setAttribute('title', 'Live project: ' + label);

      showEmbedMode(canEmbed);

      if (canEmbed) {
        // Avoid reloading the same live site when re-selecting.
        if (options.force || frame.getAttribute('src') !== src) {
          frame.setAttribute('src', src);
        }
        window.requestAnimationFrame(fitDeviceFrame);
      } else {
        // Fallback demo only when a site cannot be embedded at all.
        frame.removeAttribute('src');
        clearDeviceFrameStyles();
        startFlowDemo();
      }
    }

    deviceBtns.forEach(function (btn) {
      btn.addEventListener('click', function () {
        setDevice(btn.getAttribute('data-work-device-btn') || 'desktop');
      });
    });

    tabs.forEach(function (tab, index) {
      tab.setAttribute('tabindex', index === 0 ? '0' : '-1');
      tab.addEventListener('click', function () {
        activateTab(tab);
      });
      tab.addEventListener('keydown', function (event) {
        var key = event.key;
        var delta = 0;
        if (key === 'ArrowRight' || key === 'ArrowDown') delta = 1;
        else if (key === 'ArrowLeft' || key === 'ArrowUp') delta = -1;
        else if (key === 'Home') delta = -index;
        else if (key === 'End') delta = tabs.length - 1 - index;
        else return;

        event.preventDefault();
        var next = (index + delta + tabs.length) % tabs.length;
        tabs[next].focus();
        activateTab(tabs[next]);
      });
    });

    var resizeTimer = 0;
    function onViewportResize() {
      window.clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(fitDeviceFrame, 80);
    }
    window.addEventListener('resize', onViewportResize);
    if (typeof ResizeObserver !== 'undefined' && deviceViewport) {
      var ro = new ResizeObserver(onViewportResize);
      ro.observe(deviceViewport);
    }

    setDevice('desktop');
    activateTab(tabs[0], { force: false });
  }

  function initFaqOpenClass() {
    var items = Array.prototype.slice.call(document.querySelectorAll('.hp-faq__item')).filter(function (item) {
      return item && String(item.tagName).toLowerCase() === 'details';
    });
    if (!items.length) return;

    // Exclusive accordion: opening one closes any previously open item.
    items.forEach(function (item) {
      function sync() {
        item.classList.toggle('is-open', !!item.open);
      }

      item.addEventListener('toggle', function () {
        if (item.open) {
          items.forEach(function (other) {
            if (other !== item && other.open) {
              other.open = false;
              other.classList.remove('is-open');
            }
          });
        }
        sync();
      });
      sync();
    });

    // Ensure the first FAQ starts open when none are open yet.
    var anyOpen = items.some(function (item) {
      return !!item.open;
    });
    if (!anyOpen) {
      items[0].open = true;
      items[0].classList.add('is-open');
    }
  }

  function initServiceShutter() {
    var root = document.getElementById('our-services');
    if (!root) return;
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduce || !('IntersectionObserver' in window)) {
      root.classList.add('is-live');
      return;
    }

    function settlePhotos() {
      root.querySelectorAll('.hp-services__media img').forEach(function (img) {
        img.classList.add('is-settled');
      });
    }

    function reveal() {
      if (root.classList.contains('is-live')) return;
      root.classList.add('is-live');
      window.setTimeout(settlePhotos, 1600);
    }

    function sectionInView() {
      var rect = root.getBoundingClientRect();
      return rect.bottom > 80 && rect.top < window.innerHeight - 40;
    }

    if (sectionInView()) {
      reveal();
      return;
    }

    document.documentElement.classList.add('js-services');
    var trigger = root.querySelector('.hp-services__head') || root;
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        reveal();
        io.disconnect();
      });
    }, { threshold: 0, rootMargin: '0px 0px -8% 0px' });
    io.observe(trigger);
    io.observe(root);

    root.addEventListener('animationend', function (event) {
      if (event.animationName === 'hp-svc-photo-settle' && event.target) {
        event.target.classList.add('is-settled');
      }
    });
  }

  function initHomeSectionEnter() {
    var home = document.querySelector('.home-v2');
    if (!home) return;
    var chapters = home.querySelectorAll('[data-home-chapter]:not(#home-hero)');
    if (!chapters.length) return;
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    var viewTimeline = false;
    try {
      viewTimeline = window.CSS && (
        CSS.supports('animation-timeline', 'view()') ||
        CSS.supports('animation-timeline: view()')
      );
    } catch (err) {}
    if (viewTimeline) return;

    document.documentElement.classList.add('js-enter');
    if (!('IntersectionObserver' in window)) {
      Array.prototype.forEach.call(chapters, function (chapter) {
        chapter.classList.add('is-in');
      });
      return;
    }

    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        entry.target.classList.add('is-in');
        io.unobserve(entry.target);
      });
    }, { threshold: 0.22, rootMargin: '0px 0px -18% 0px' });

    Array.prototype.forEach.call(chapters, function (chapter) {
      io.observe(chapter);
    });

    window.requestAnimationFrame(function () {
      document.documentElement.classList.add('is-enter-ready');
    });
  }

  function initHomeJourney() {
    var home = document.querySelector('.home-v2');
    if (!home || home.getAttribute('data-home-journey-ready') === 'true') return;

    var chapters = [];
    Array.prototype.forEach.call(home.children, function (child) {
      if (child.nodeType === 1 && child.hasAttribute('data-home-chapter') && child.id) {
        chapters.push(child);
      }
    });
    if (!chapters.length) return;
    home.setAttribute('data-home-journey-ready', 'true');

    var motionQuery = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;

    function chapterLabel(chapter) {
      var labelledby = chapter.getAttribute('aria-labelledby');
      var labelled = labelledby ? document.getElementById(labelledby) : null;
      var text = labelled && labelled.textContent ? labelled.textContent : chapter.getAttribute('aria-label');
      return String(text || 'Section').replace(/\s+/g, ' ').trim();
    }

    function chapterIndex(id) {
      var index = 0;
      chapters.forEach(function (chapter, i) {
        if (chapter.id === id) index = i;
      });
      return index;
    }

    function furthestVisibleIndex() {
      var found = 0;
      chapters.forEach(function (chapter, i) {
        var rect = chapter.getBoundingClientRect();
        if (rect.bottom > 0 && rect.top < window.innerHeight) found = i;
      });
      return found;
    }

    var nav = document.createElement('nav');
    nav.className = 'home-journey';
    nav.setAttribute('aria-label', 'Homepage sections');
    nav.setAttribute('data-home-journey', '');

    var bar = document.createElement('div');
    bar.className = 'home-journey__bar';
    bar.setAttribute('role', 'progressbar');
    bar.setAttribute('aria-valuemin', '0');
    bar.setAttribute('aria-valuemax', '100');
    bar.setAttribute('aria-valuenow', '0');
    bar.setAttribute('aria-label', 'Homepage progress');

    var fill = document.createElement('span');
    fill.className = 'home-journey__bar-fill';
    fill.setAttribute('data-home-progress', '');
    bar.appendChild(fill);

    var currentLabel = document.createElement('p');
    currentLabel.className = 'home-journey__current';
    currentLabel.setAttribute('aria-hidden', 'true');

    var list = document.createElement('ol');
    list.className = 'home-journey__list';
    var links = [];

    chapters.forEach(function (chapter) {
      var item = document.createElement('li');
      var link = document.createElement('a');
      link.className = 'home-journey__link';
      link.href = '#' + chapter.id;
      link.setAttribute('data-home-link', chapter.id);
      link.setAttribute('aria-label', chapterLabel(chapter));
      var dot = document.createElement('span');
      dot.className = 'home-journey__dot';
      dot.setAttribute('aria-hidden', 'true');
      link.appendChild(dot);
      item.appendChild(link);
      list.appendChild(item);
      links.push(link);
    });

    nav.appendChild(bar);
    nav.appendChild(currentLabel);
    nav.appendChild(list);

    var currentId = '';

    function setActive(id) {
      if (!id || id === currentId) return;
      currentId = id;
      var index = chapterIndex(id);
      chapters.forEach(function (chapter, i) {
        if (i <= index) chapter.classList.add('is-seen');
        if (i > 0 && i <= index) chapter.classList.add('is-bridged');
        chapter.classList.toggle('is-chapter', i === index);
      });
      links.forEach(function (link, i) {
        var on = i === index;
        link.classList.toggle('is-current', on);
        link.classList.toggle('is-complete', i < index);
        if (on) link.setAttribute('aria-current', 'location');
        else link.removeAttribute('aria-current');
      });
      var amount = (index + 1) / chapters.length;
      fill.style.transform = 'scaleX(' + amount + ')';
      bar.setAttribute('aria-valuenow', String(Math.round(amount * 100)));
      var label = chapterLabel(chapters[index]);
      bar.setAttribute('aria-valuetext', label);
      currentLabel.textContent = label;
    }

    var initialIndex = furthestVisibleIndex();
    var hashId = (window.location.hash || '').replace('#', '');
    chapters.forEach(function (chapter, i) {
      if (chapter.id === hashId) initialIndex = Math.max(initialIndex, i);
    });
    setActive(chapters[initialIndex].id);
    home.insertBefore(nav, home.firstChild);

    var motionReady = false;

    function syncMotion() {
      var reduced = !!(motionQuery && motionQuery.matches);
      home.classList.toggle('journey-motion', !reduced);
      if (reduced) {
        home.classList.remove('journey-ready');
        return;
      }
      if (motionReady) home.classList.add('journey-ready');
    }

    syncMotion();
    if (motionQuery && motionQuery.addEventListener) {
      motionQuery.addEventListener('change', syncMotion);
    } else if (motionQuery && motionQuery.addListener) {
      motionQuery.addListener(syncMotion);
    }

    window.requestAnimationFrame(function () {
      window.requestAnimationFrame(function () {
        motionReady = true;
        if (!motionQuery || !motionQuery.matches) home.classList.add('journey-ready');
      });
    });

    links.forEach(function (link) {
      link.addEventListener('click', function () {
        var id = link.getAttribute('data-home-link');
        if (id) setActive(id);
      });
    });

    if ('IntersectionObserver' in window) {
      var visiblePx = {};
      var chapterObserver = new IntersectionObserver(
        function (entries) {
          entries.forEach(function (entry) {
            visiblePx[entry.target.id] = entry.isIntersecting ? entry.intersectionRect.height : 0;
          });
          var bestId = '';
          var bestPx = 0;
          chapters.forEach(function (chapter) {
            var height = visiblePx[chapter.id] || 0;
            if (height > bestPx + 1) {
              bestPx = height;
              bestId = chapter.id;
            } else if (height > 0 && Math.abs(height - bestPx) <= 1) {
              bestId = chapter.id;
            }
          });
          var atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
          if (atBottom) bestId = chapters[chapters.length - 1].id;
          if (bestId) setActive(bestId);
        },
        {
          root: null,
          rootMargin: '-12% 0px -38% 0px',
          threshold: [0, 0.15, 0.3, 0.45, 0.6, 0.75, 1]
        }
      );
      chapters.forEach(function (chapter) {
        chapterObserver.observe(chapter);
      });

      var scrollTick = false;
      window.addEventListener('scroll', function () {
        if (scrollTick) return;
        scrollTick = true;
        window.requestAnimationFrame(function () {
          scrollTick = false;
          var atBottom = window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4;
          if (atBottom) setActive(chapters[chapters.length - 1].id);
        });
      }, { passive: true });
    } else {
      chapters.forEach(function (chapter, i) {
        chapter.classList.add('is-seen');
        if (i > 0) chapter.classList.add('is-bridged');
      });
      home.classList.remove('journey-motion');
      home.classList.remove('journey-ready');
    }
  }

  (function initBrandTrustStage() {
    var roots = document.querySelectorAll('[data-ap-brands]');
    if (!roots.length) return;

    var reduceMotion =
      window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    roots.forEach(function (root) {
      var stage = root.querySelector('[data-brands-stage]');
      var spotlight = root.querySelector('[data-brands-spotlight]');
      var tiles = root.querySelectorAll('[data-brand-tile]');
      var ribbon = root.querySelector('[data-brands-ribbon]');

      if (stage && spotlight && !reduceMotion) {
        stage.addEventListener('pointermove', function (event) {
          var rect = stage.getBoundingClientRect();
          var x = event.clientX - rect.left;
          var y = event.clientY - rect.top;
          spotlight.style.left = x + 'px';
          spotlight.style.top = y + 'px';
          stage.classList.add('is-lit');
        });
        stage.addEventListener('pointerleave', function () {
          stage.classList.remove('is-lit');
        });
      }

      tiles.forEach(function (tile) {
        tile.addEventListener('mouseenter', function () {
          tiles.forEach(function (other) {
            other.classList.toggle('is-active', other === tile);
          });
          root.classList.add('is-paused');
        });
        tile.addEventListener('mouseleave', function () {
          tile.classList.remove('is-active');
          root.classList.remove('is-paused');
        });
        tile.addEventListener('focus', function () {
          tiles.forEach(function (other) {
            other.classList.toggle('is-active', other === tile);
          });
          root.classList.add('is-paused');
        });
        tile.addEventListener('blur', function () {
          tile.classList.remove('is-active');
          root.classList.remove('is-paused');
        });
      });

      if (ribbon) {
        ribbon.addEventListener('mouseenter', function () {
          root.classList.add('is-paused');
        });
        ribbon.addEventListener('mouseleave', function () {
          root.classList.remove('is-paused');
        });
      }
    });
  })();

  (function initContactServiceSelects() {
    var roots = document.querySelectorAll('[data-cp-select]');
    if (!roots.length) return;

    function closeAll(except) {
      roots.forEach(function (root) {
        if (except && root === except) return;
        root.classList.remove('is-open');
        var trigger = root.querySelector('.cp-select__trigger');
        if (trigger) trigger.setAttribute('aria-expanded', 'false');
      });
    }

    roots.forEach(function (root, index) {
      var native = root.querySelector('select.cp-select__native');
      if (!native || root.getAttribute('data-enhanced') === 'true') return;
      root.setAttribute('data-enhanced', 'true');
      root.classList.add('is-enhanced');

      var labelId = native.getAttribute('aria-labelledby') || '';
      var listId = 'cp-select-list-' + index;
      var options = Array.prototype.slice.call(native.options).filter(function (opt) {
        return !opt.disabled && opt.value !== '';
      });

      var trigger = document.createElement('button');
      trigger.type = 'button';
      trigger.className = 'cp-select__trigger';
      trigger.setAttribute('aria-haspopup', 'listbox');
      trigger.setAttribute('aria-expanded', 'false');
      trigger.setAttribute('aria-controls', listId);
      if (labelId) trigger.setAttribute('aria-labelledby', labelId);

      var valueEl = document.createElement('span');
      valueEl.className = 'cp-select__value is-placeholder';
      valueEl.textContent = native.options[native.selectedIndex]
        ? native.options[native.selectedIndex].textContent
        : 'Select a service';

      var chevron = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      chevron.setAttribute('class', 'cp-select__chevron');
      chevron.setAttribute('viewBox', '0 0 24 24');
      chevron.setAttribute('fill', 'none');
      chevron.setAttribute('stroke', 'currentColor');
      chevron.setAttribute('stroke-width', '2.2');
      chevron.setAttribute('stroke-linecap', 'round');
      chevron.setAttribute('stroke-linejoin', 'round');
      chevron.setAttribute('aria-hidden', 'true');
      var chevronPath = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      chevronPath.setAttribute('d', 'm6 9 6 6 6-6');
      chevron.appendChild(chevronPath);

      trigger.appendChild(valueEl);
      trigger.appendChild(chevron);

      var menu = document.createElement('ul');
      menu.className = 'cp-select__menu';
      menu.id = listId;
      menu.setAttribute('role', 'listbox');
      menu.setAttribute('tabindex', '-1');
      if (labelId) menu.setAttribute('aria-labelledby', labelId);

      var optionButtons = [];

      options.forEach(function (opt, optIndex) {
        var item = document.createElement('li');
        item.setAttribute('role', 'presentation');

        var btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'cp-select__option';
        btn.setAttribute('role', 'option');
        btn.setAttribute('data-value', opt.value);
        btn.setAttribute('aria-selected', 'false');
        btn.id = listId + '-opt-' + optIndex;
        btn.textContent = opt.textContent;

        btn.addEventListener('click', function () {
          choose(opt.value, opt.textContent);
          closeMenu();
          trigger.focus();
        });

        item.appendChild(btn);
        menu.appendChild(item);
        optionButtons.push(btn);
      });

      function syncFromNative() {
        var selected = native.options[native.selectedIndex];
        var hasValue = !!(native.value && selected && !selected.disabled);
        valueEl.textContent = hasValue
          ? selected.textContent
          : (native.options[0] ? native.options[0].textContent : 'Select a service');
        valueEl.classList.toggle('is-placeholder', !hasValue);
        optionButtons.forEach(function (btn) {
          var selectedOpt = btn.getAttribute('data-value') === native.value;
          btn.classList.toggle('is-selected', selectedOpt);
          btn.setAttribute('aria-selected', selectedOpt ? 'true' : 'false');
        });
      }

      function choose(value, label) {
        native.value = value;
        try {
          native.dispatchEvent(new Event('change', { bubbles: true }));
          native.dispatchEvent(new Event('input', { bubbles: true }));
        } catch (err) {}
        valueEl.textContent = label;
        valueEl.classList.remove('is-placeholder');
        optionButtons.forEach(function (btn) {
          var selectedOpt = btn.getAttribute('data-value') === value;
          btn.classList.toggle('is-selected', selectedOpt);
          btn.setAttribute('aria-selected', selectedOpt ? 'true' : 'false');
        });
        native.setCustomValidity('');
      }

      function openMenu() {
        closeAll(root);
        root.classList.add('is-open');
        trigger.setAttribute('aria-expanded', 'true');
        var selectedBtn = menu.querySelector('.cp-select__option.is-selected') || optionButtons[0];
        if (selectedBtn) {
          optionButtons.forEach(function (btn) {
            btn.classList.toggle('is-active', btn === selectedBtn);
          });
          window.requestAnimationFrame(function () {
            selectedBtn.focus();
          });
        }
      }

      function closeMenu() {
        root.classList.remove('is-open');
        trigger.setAttribute('aria-expanded', 'false');
        optionButtons.forEach(function (btn) {
          btn.classList.remove('is-active');
        });
      }

      function moveActive(delta) {
        if (!optionButtons.length) return;
        var current = menu.querySelector('.cp-select__option.is-active');
        var idx = current ? optionButtons.indexOf(current) : -1;
        var next = (idx + delta + optionButtons.length) % optionButtons.length;
        optionButtons.forEach(function (btn, i) {
          btn.classList.toggle('is-active', i === next);
        });
        optionButtons[next].focus();
      }

      trigger.addEventListener('click', function () {
        if (root.classList.contains('is-open')) closeMenu();
        else openMenu();
      });

      trigger.addEventListener('keydown', function (event) {
        if (event.key === 'ArrowDown' || event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          openMenu();
        }
      });

      menu.addEventListener('keydown', function (event) {
        if (event.key === 'ArrowDown') {
          event.preventDefault();
          moveActive(1);
        } else if (event.key === 'ArrowUp') {
          event.preventDefault();
          moveActive(-1);
        } else if (event.key === 'Home') {
          event.preventDefault();
          optionButtons[0].focus();
          optionButtons.forEach(function (btn, i) {
            btn.classList.toggle('is-active', i === 0);
          });
        } else if (event.key === 'End') {
          event.preventDefault();
          optionButtons[optionButtons.length - 1].focus();
          optionButtons.forEach(function (btn, i) {
            btn.classList.toggle('is-active', i === optionButtons.length - 1);
          });
        } else if (event.key === 'Escape') {
          event.preventDefault();
          closeMenu();
          trigger.focus();
        } else if (event.key === 'Tab') {
          closeMenu();
        }
      });

      root.appendChild(trigger);
      root.appendChild(menu);
      syncFromNative();
      native.addEventListener('invalid', function () {
        native.setCustomValidity(native.value ? '' : 'Please select a service');
      });
    });

    document.addEventListener('click', function (event) {
      if (event.target.closest('[data-cp-select]')) return;
      closeAll();
    });

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') closeAll();
    });
  })();

  (function initDeviceCards() {
    var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
    var liveModes = {
      desktop: { width: 1280, label: 'Windows' },
      tablet: { width: 768, label: 'Tablet' },
      mobile: { width: 390, label: 'Mobile' }
    };

    function fitWpLiveFrame(root) {
      if (!root) return;
      var browser = root.querySelector('[data-wp-live-browser]');
      var shell = root.querySelector('[data-wp-live-shell]');
      var viewport = root.querySelector('[data-wp-live-viewport]');
      var iframe = root.querySelector('[data-wp-live-frame]');
      if (!browser || !shell || !viewport || !iframe || iframe.hidden) {
        if (shell) {
          shell.style.width = '';
          shell.style.height = '';
        }
        if (iframe) {
          iframe.style.width = '';
          iframe.style.height = '';
          iframe.style.transform = '';
          iframe.style.transformOrigin = '';
        }
        return;
      }

      var mode = browser.getAttribute('data-work-device') || 'desktop';
      var meta = liveModes[mode] || liveModes.desktop;
      var layoutWidth = meta.width || 1280;
      var padX = mode === 'desktop' ? 0 : 24;
      var padY = mode === 'desktop' ? 0 : 36;
      var availableW = Math.max(240, viewport.clientWidth - padX);
      var availableH = Math.max(280, viewport.clientHeight - padY);
      var scale = Math.min(1, availableW / layoutWidth);

      shell.style.width = Math.round(layoutWidth * scale) + 'px';
      shell.style.height = availableH + 'px';
      iframe.style.width = layoutWidth + 'px';
      iframe.style.height = Math.round(availableH / scale) + 'px';
      iframe.style.transformOrigin = 'top left';
      iframe.style.transform = 'scale(' + scale + ')';
    }

    function syncLivePosters(root, device) {
      var posters = Array.prototype.slice.call(root.querySelectorAll('[data-wp-live-posters] [data-pane]'));
      posters.forEach(function (img) {
        var on = img.getAttribute('data-pane') === device;
        img.classList.toggle('is-active', on);
        if (on) img.removeAttribute('hidden');
        else img.setAttribute('hidden', '');
      });
    }

    function setLiveDevice(root, device, opts) {
      opts = opts || {};
      var browser = root.querySelector('[data-wp-live-browser]');
      var shell = root.querySelector('[data-wp-live-shell]');
      var buttons = Array.prototype.slice.call(root.querySelectorAll('[data-device]'));
      var next = liveModes[device] ? device : 'desktop';
      if (!browser) return;

      buttons.forEach(function (btn) {
        var on = btn.getAttribute('data-device') === next;
        btn.classList.toggle('is-active', on);
        btn.setAttribute('aria-selected', on ? 'true' : 'false');
        btn.setAttribute('tabindex', on ? '0' : '-1');
        if (on && opts.focus && typeof btn.focus === 'function') btn.focus();
      });

      Object.keys(liveModes).forEach(function (key) {
        browser.classList.toggle('is-device-' + key, key === next);
      });
      browser.setAttribute('data-work-device', next);
      if (shell) shell.setAttribute('data-active', next);
      root.classList.toggle('is-device-desktop', next === 'desktop');
      root.classList.toggle('is-device-tablet', next === 'tablet');
      root.classList.toggle('is-device-mobile', next === 'mobile');
      syncLivePosters(root, next);
      window.requestAnimationFrame(function () {
        fitWpLiveFrame(root);
      });
    }

    function bindLiveRoot(root) {
      if (!root || root._wpLiveBound) return;
      var switcher = root.querySelector('.wp-device__switch');
      var buttons = Array.prototype.slice.call(root.querySelectorAll('[data-device]'));
      var iframe = root.querySelector('[data-wp-live-frame]');
      if (!buttons.length || !iframe) return;
      root._wpLiveBound = true;
      root._wpDeviceBound = true;

      function setDevice(device, opts) {
        setLiveDevice(root, device, opts);
      }

      root._wpSetDevice = setDevice;
      root._wpFitLive = function () {
        fitWpLiveFrame(root);
      };

      buttons.forEach(function (btn) {
        btn.addEventListener('click', function () {
          setDevice(btn.getAttribute('data-device'));
        });
      });

      if (switcher) {
        switcher.addEventListener('keydown', function (event) {
          var current = document.activeElement;
          var index = buttons.indexOf(current);
          if (index < 0) return;
          var next = index;
          if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = (index + 1) % buttons.length;
          else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = (index - 1 + buttons.length) % buttons.length;
          else if (event.key === 'Home') next = 0;
          else if (event.key === 'End') next = buttons.length - 1;
          else return;
          event.preventDefault();
          setDevice(buttons[next].getAttribute('data-device'), { focus: true });
        });
      }

      iframe.addEventListener('load', function () {
        root.classList.add('is-live-ready');
        fitWpLiveFrame(root);
      });
      iframe.addEventListener('error', function () {
        var fallback = root.querySelector('[data-wp-live-fallback]');
        if (fallback) {
          fallback.hidden = false;
          iframe.hidden = true;
        }
      });

      setLiveDevice(root, 'desktop');
      window.addEventListener('resize', function () {
        fitWpLiveFrame(root);
      }, { passive: true });
    }

    function bindDeviceRoot(root) {
      if (!root || root._wpDeviceBound) return;

      if (root.hasAttribute('data-wp-live') || root.querySelector('[data-wp-live-frame]')) {
        bindLiveRoot(root);
        return;
      }

      var switcher = root.querySelector('.wp-device__switch');
      var buttons = Array.prototype.slice.call(root.querySelectorAll('[data-device]'));
      var frame = root.querySelector('[data-device-frame]');
      var panes = Array.prototype.slice.call(root.querySelectorAll('[data-pane]'));
      if (!buttons.length || !frame || !panes.length) return;
      root._wpDeviceBound = true;

      function setDevice(device, opts) {
        opts = opts || {};
        var morphMs = reduceMotion.matches ? 0 : 320;
        buttons.forEach(function (other) {
          var on = other.getAttribute('data-device') === device;
          other.classList.toggle('is-active', on);
          other.setAttribute('aria-selected', on ? 'true' : 'false');
          other.setAttribute('tabindex', on ? '0' : '-1');
          if (on && opts.focus && typeof other.focus === 'function') other.focus();
        });
        if (morphMs) frame.classList.add('is-morphing');
        frame.setAttribute('data-active', device);
        panes.forEach(function (pane) {
          var on = pane.getAttribute('data-pane') === device;
          pane.classList.toggle('is-active', on);
          pane.setAttribute('aria-hidden', on ? 'false' : 'true');
          if (on) pane.removeAttribute('hidden');
          else pane.setAttribute('hidden', '');
        });
        if (frame._morphTimer) clearTimeout(frame._morphTimer);
        if (morphMs) {
          frame._morphTimer = setTimeout(function () {
            frame.classList.remove('is-morphing');
          }, morphMs);
        } else {
          frame.classList.remove('is-morphing');
        }
      }

      root._wpSetDevice = setDevice;

      buttons.forEach(function (btn) {
        btn.addEventListener('click', function () {
          setDevice(btn.getAttribute('data-device'));
        });
      });

      if (switcher) {
        switcher.addEventListener('keydown', function (event) {
          var current = document.activeElement;
          var index = buttons.indexOf(current);
          if (index < 0) return;
          var next = index;
          if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = (index + 1) % buttons.length;
          else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = (index - 1 + buttons.length) % buttons.length;
          else if (event.key === 'Home') next = 0;
          else if (event.key === 'End') next = buttons.length - 1;
          else return;
          event.preventDefault();
          setDevice(buttons[next].getAttribute('data-device'), { focus: true });
        });
      }
    }

    document.querySelectorAll('[data-device-card], [data-device-stage]').forEach(bindDeviceRoot);
    document.querySelectorAll('[data-wp-stage]').forEach(function (stage) {
      if (stage.querySelector('[data-device-card], [data-device-stage]')) return;
      bindDeviceRoot(stage);
    });
    window.__wpBindDeviceRoot = bindDeviceRoot;
    window.__wpFitLiveFrame = fitWpLiveFrame;
  })();

  (function initWebsitePortfolioLandings() {
    var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

    function parseProjectsJson() {
      var el = document.getElementById('wp-projects-data');
      if (!el) return {};
      try {
        var raw = JSON.parse(el.textContent || '[]');
        var map = {};
        if (Array.isArray(raw)) {
          raw.forEach(function (item) {
            if (item && (item.id || item.slug)) map[String(item.id || item.slug)] = item;
          });
        } else if (raw && typeof raw === 'object') {
          map = raw;
        }
        return map;
      } catch (err) {
        return {};
      }
    }

    function readProjectFromTab(tab, jsonMap) {
      var id = tab.getAttribute('data-project-id') || '';
      var fromJson = (jsonMap && id && jsonMap[id]) || {};
      var previews = fromJson.previews || {};
      return {
        id: id,
        name: tab.getAttribute('data-name') || fromJson.name || '',
        category: tab.getAttribute('data-category') || fromJson.category || '',
        industry: tab.getAttribute('data-industry') || fromJson.industry || tab.getAttribute('data-category') || fromJson.category || '',
        summary: tab.getAttribute('data-summary') || fromJson.summary || '',
        url: tab.getAttribute('data-url') || fromJson.url || '',
        previewOnly: tab.getAttribute('data-preview-only') === 'true' || fromJson.preview_only === true,
        previewDesktop: tab.getAttribute('data-preview-desktop') || previews.desktop || '',
        previewTablet: tab.getAttribute('data-preview-tablet') || previews.tablet || '',
        previewMobile: tab.getAttribute('data-preview-mobile') || previews.mobile || ''
      };
    }

    function setPaneImage(pane, src, alt) {
      if (!pane) return;
      var img = pane.querySelector('img');
      var placeholder = pane.querySelector('.wp-device__placeholder');
      if (src) {
        if (!img) {
          img = document.createElement('img');
          img.loading = 'lazy';
          img.decoding = 'async';
          pane.insertBefore(img, pane.firstChild);
        }
        if (img.getAttribute('src') !== src) img.setAttribute('src', src);
        img.setAttribute('alt', alt || '');
        if (placeholder) placeholder.setAttribute('hidden', '');
        img.removeAttribute('hidden');
      } else if (img) {
        img.setAttribute('hidden', '');
        if (!placeholder) {
          placeholder = document.createElement('div');
          placeholder.className = 'wp-device__placeholder';
          placeholder.setAttribute('role', 'img');
          placeholder.innerHTML = '<span>Preview</span>';
          pane.appendChild(placeholder);
        }
        placeholder.removeAttribute('hidden');
      }
    }

    function hostFromUrl(url) {
      if (!url) return '';
      return String(url).replace(/^https?:\/\//i, '').replace(/\/$/, '');
    }

    function syncLiveBrowser(deviceRoot, project) {
      if (!deviceRoot) return;
      var browser = deviceRoot.querySelector('[data-wp-live-browser]');
      var deviceSwitch = deviceRoot.querySelector('.wp-device__switch');
      var staticPreview = deviceRoot.querySelector('.wp-device__static-preview');
      var url = project.url || '';
      deviceRoot.setAttribute('data-live-url', url);
      if (url && !project.previewOnly) deviceRoot.setAttribute('data-wp-live', '');
      else deviceRoot.removeAttribute('data-wp-live');
      if (project.previewOnly) {
        deviceRoot.classList.add('wp-device--image-only');
        if (browser) browser.hidden = true;
        var inactiveFrame = deviceRoot.querySelector('[data-wp-live-frame]');
        if (inactiveFrame) inactiveFrame.removeAttribute('src');
        if (deviceSwitch) deviceSwitch.hidden = true;
        if (!staticPreview) {
          staticPreview = document.createElement('div');
          staticPreview.className = 'wp-device__static-preview';
          deviceRoot.appendChild(staticPreview);
        }
        if (project.previewDesktop) {
          var staticImage = staticPreview.querySelector('img');
          if (!staticImage) {
            staticImage = document.createElement('img');
            staticImage.loading = 'lazy';
            staticImage.decoding = 'async';
            staticPreview.appendChild(staticImage);
          }
          staticImage.src = project.previewDesktop;
          staticImage.alt = (project.name || 'Project') + ' website preview';
        }
        staticPreview.hidden = false;
        return;
      }
      deviceRoot.classList.remove('wp-device--image-only');
      if (browser) browser.hidden = false;
      if (deviceSwitch) deviceSwitch.hidden = false;
      if (staticPreview) staticPreview.hidden = true;
      var iframe = deviceRoot.querySelector('[data-wp-live-frame]');
      var address = deviceRoot.querySelector('[data-wp-live-address]');
      var openLink = deviceRoot.querySelector('[data-wp-live-open]');
      var fallback = deviceRoot.querySelector('[data-wp-live-fallback]');
      var posters = Array.prototype.slice.call(deviceRoot.querySelectorAll('[data-wp-live-posters] [data-pane]'));

      if (address) {
        address.href = url || '#';
        address.textContent = hostFromUrl(url) || 'Website';
      }
      if (openLink) openLink.href = url || '#';

      if (iframe) {
        iframe.setAttribute('title', 'Live website: ' + (project.name || hostFromUrl(url) || 'project'));
        if (url) {
          iframe.hidden = false;
          if (iframe.getAttribute('src') !== url) iframe.setAttribute('src', url);
          deviceRoot.classList.remove('is-live-blocked');
          if (fallback) fallback.hidden = true;
        } else {
          iframe.removeAttribute('src');
          iframe.hidden = true;
        }
      }

      var paneMap = {
        desktop: project.previewDesktop,
        tablet: project.previewTablet,
        mobile: project.previewMobile
      };
      posters.forEach(function (img) {
        var device = img.getAttribute('data-pane');
        var src = paneMap[device] || '';
        if (src) {
          if (img.getAttribute('src') !== src) img.setAttribute('src', src);
          img.setAttribute('alt', (project.name || 'Project') + ' ' + device + ' preview');
        }
      });

      Object.keys(paneMap).forEach(function (device) {
        var pane = deviceRoot.querySelector('.wp-device__pane[data-pane="' + device + '"]');
        setPaneImage(pane, paneMap[device], (project.name || 'Project') + ' ' + device + ' preview');
      });

      if (typeof window.__wpBindDeviceRoot === 'function') {
        window.__wpBindDeviceRoot(deviceRoot);
      }
      if (typeof deviceRoot._wpSetDevice === 'function') {
        deviceRoot._wpSetDevice('desktop');
      } else if (typeof window.__wpFitLiveFrame === 'function') {
        window.__wpFitLiveFrame(deviceRoot);
      }
    }

    function syncStage(stage, project) {
      if (!stage || !project) return;
      var nameEl = stage.querySelector('[data-wp-stage-name], .wp-showcase__name');
      var catEl = stage.querySelector('[data-wp-stage-category], .wp-showcase__cat');
      var summaryEl = stage.querySelector('[data-wp-stage-summary], .wp-showcase__summary');
      var linkEl = stage.querySelector('[data-wp-stage-link], .wp-showcase__link');

      if (nameEl) nameEl.textContent = project.name || '';
      if (catEl) {
        catEl.textContent = project.category || '';
        catEl.hidden = !project.category;
      }
      if (summaryEl) {
        summaryEl.textContent = project.summary || '';
        summaryEl.hidden = !project.summary;
      }
      if (linkEl) {
        if (project.url) {
          linkEl.href = project.url;
          linkEl.hidden = false;
          linkEl.removeAttribute('aria-disabled');
        } else {
          linkEl.removeAttribute('href');
          linkEl.hidden = true;
        }
      }

      var deviceRoot = stage.querySelector('[data-device-stage], [data-device-card], .wp-device') || stage;
      syncLiveBrowser(deviceRoot, project);
    }

    function initLanding(root) {
      var jsonMap = parseProjectsJson();
      var tabs = Array.prototype.slice.call(root.querySelectorAll('[data-wp-project-tab]'));
      var stage = root.querySelector('[data-wp-stage]');
      var filters = Array.prototype.slice.call(root.querySelectorAll('[data-wp-filter]'));
      var sticky = root.querySelector('[data-wp-sticky]');
      var reveals = Array.prototype.slice.call(root.querySelectorAll('[data-wp-reveal]'));
      var filterable = Array.prototype.slice.call(
        root.querySelectorAll('[data-wp-project-tab], .wp-rail__item[data-category], .wp-card[data-category], [data-wp-filterable]')
      );

      function visibleTabs() {
        return tabs.filter(function (tab) {
          return !tab.classList.contains('is-filtered-out') && tab.offsetParent !== null;
        });
      }

      function activateTab(tab, opts) {
        opts = opts || {};
        if (!tab || tab.classList.contains('is-filtered-out')) return;
        tabs.forEach(function (other) {
          var on = other === tab;
          other.classList.toggle('is-active', on);
          other.setAttribute('aria-selected', on ? 'true' : 'false');
          if (other.hasAttribute('tabindex')) other.setAttribute('tabindex', on ? '0' : '-1');
        });
        syncStage(stage, readProjectFromTab(tab, jsonMap));
        if (opts.focus && typeof tab.focus === 'function') tab.focus();
      }

      tabs.forEach(function (tab) {
        tab.addEventListener('click', function () {
          activateTab(tab);
        });
      });

      if (tabs.length) {
        var tablist = tabs[0].closest('[role="tablist"], .wp-showcase__tabs, .wp-rail');
        if (tablist) {
          tablist.addEventListener('keydown', function (event) {
            var list = visibleTabs();
            var current = document.activeElement;
            var index = list.indexOf(current);
            if (index < 0) return;
            var next = index;
            if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = (index + 1) % list.length;
            else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = (index - 1 + list.length) % list.length;
            else if (event.key === 'Home') next = 0;
            else if (event.key === 'End') next = list.length - 1;
            else return;
            event.preventDefault();
            activateTab(list[next], { focus: true });
          });
        }

        var initial = tabs.find(function (t) {
          return t.classList.contains('is-active') || t.getAttribute('aria-selected') === 'true';
        }) || tabs[0];
        activateTab(initial);
      }

      function applyFilter(key) {
        var normalized = (key || 'all').toLowerCase();
        var isAll = !normalized || normalized === 'all' || normalized === '*';

        filters.forEach(function (chip) {
          var chipKey = (chip.getAttribute('data-filter-key') || chip.getAttribute('data-wp-filter') || chip.textContent || '').trim().toLowerCase();
          var active = isAll ? (chipKey === 'all' || chipKey === '*' || chipKey === '') : chipKey === normalized;
          if (!isAll && (chipKey === 'all' || chipKey === '*')) active = false;
          if (isAll && !(chipKey === 'all' || chipKey === '*' || chipKey === '')) active = false;
          // Prefer explicit is-active from matching key
          var explicit = chip.getAttribute('data-filter-key');
          if (explicit != null) {
            var e = explicit.trim().toLowerCase();
            active = isAll ? (e === 'all' || e === '*' || e === '') : e === normalized;
          }
          chip.classList.toggle('is-active', active);
          chip.setAttribute('aria-pressed', active ? 'true' : 'false');
        });

        filterable.forEach(function (el) {
          var cat = (el.getAttribute('data-category') || '').toLowerCase();
          var industry = (el.getAttribute('data-industry') || '').toLowerCase();
          var match = isAll || cat === normalized || industry === normalized ||
            cat.indexOf(normalized) !== -1 || industry.indexOf(normalized) !== -1;
          el.classList.toggle('is-filtered-out', !match);
        });

        var stillActive = tabs.find(function (t) {
          return t.classList.contains('is-active') && !t.classList.contains('is-filtered-out');
        });
        if (!stillActive) {
          var firstVisible = visibleTabs()[0];
          if (firstVisible) activateTab(firstVisible);
        }
      }

      filters.forEach(function (chip) {
        chip.addEventListener('click', function () {
          var key = chip.getAttribute('data-filter-key');
          if (key == null || key === '') {
            var raw = (chip.getAttribute('data-wp-filter') || '').trim();
            key = raw && raw !== 'true' ? raw : (chip.textContent || '').trim();
          }
          applyFilter(key);
        });
      });

      if (reveals.length) {
        if (reduceMotion.matches || typeof IntersectionObserver === 'undefined') {
          reveals.forEach(function (el) {
            el.classList.add('is-inview');
          });
        } else {
          var io = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
              if (entry.isIntersecting) {
                entry.target.classList.add('is-inview');
                io.unobserve(entry.target);
              }
            });
          }, { rootMargin: '0px 0px -8% 0px', threshold: 0.12 });
          reveals.forEach(function (el) {
            io.observe(el);
          });
        }
      }

      if (sticky) {
        var hero = root.querySelector('.wp-hero') || root.querySelector('[data-wp-hero]');
        var ticking = false;

        function updateSticky() {
          ticking = false;
          var stuck = false;
          if (hero) {
            var rect = hero.getBoundingClientRect();
            stuck = rect.bottom <= 8;
          } else {
            stuck = window.scrollY > 72;
          }
          sticky.classList.toggle('is-stuck', stuck);
        }

        function onScroll() {
          if (ticking) return;
          ticking = true;
          window.requestAnimationFrame(updateSticky);
        }

        window.addEventListener('scroll', onScroll, { passive: true });
        window.addEventListener('resize', onScroll, { passive: true });
        updateSticky();
      }

      if (stage && typeof window.__wpBindDeviceRoot === 'function') {
        var nestedDevice = stage.querySelector('[data-device-card], [data-device-stage]');
        window.__wpBindDeviceRoot(nestedDevice || stage);
      }
    }

    document.querySelectorAll('[data-wp-landing]').forEach(initLanding);
  })();

  (function initFloatContact() {
    var dock = document.querySelector('[data-float-contact]');
    if (!dock) return;

    var SHOW_AT = 0.25;
    var visible = false;
    var ticking = false;

    function scrollProgress() {
      var maxScroll = document.documentElement.scrollHeight - window.innerHeight;
      if (maxScroll <= 0) return 1;
      return Math.min(1, Math.max(0, window.scrollY / maxScroll));
    }

    function update() {
      ticking = false;
      var shouldShow = scrollProgress() >= SHOW_AT;
      if (shouldShow === visible) return;
      visible = shouldShow;
      dock.classList.toggle('is-visible', visible);
      dock.setAttribute('aria-hidden', visible ? 'false' : 'true');
    }

    function onScroll() {
      if (ticking) return;
      ticking = true;
      window.requestAnimationFrame(update);
    }

    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll, { passive: true });
    update();
  })();
})();
