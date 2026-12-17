(function () {
  'use strict';
  var measurementId = 'G-4BSML4TG35';
  var storageKey = 'hotdog_analytics_opt_out';
  var pageUrl = new URL(window.location.href);
  var preference = pageUrl.searchParams.get('analytics');
  var excluded = preference === 'off';
  var saved = false;

  // Decide before loading Google Analytics, including on the exclusion visit.
  try {
    if (preference === 'off') localStorage.setItem(storageKey, '1');
    if (preference === 'on') localStorage.removeItem(storageKey);
    excluded = excluded || localStorage.getItem(storageKey) === '1';
    saved = localStorage.getItem(storageKey) === '1';
  } catch (error) { /* A first-party cookie also supports blocked local storage. */ }
  if (preference === 'off' || preference === 'on') {
    document.cookie = storageKey + '=' + (preference === 'off' ? '1' : '') +
      '; Path=/; Max-Age=' + (preference === 'off' ? '31536000' : '0') +
      '; SameSite=Lax' + (pageUrl.protocol === 'https:' ? '; Secure' : '');
    pageUrl.searchParams.delete('analytics');
    window.history.replaceState(null, '', pageUrl.pathname + pageUrl.search + pageUrl.hash);
  }
  var cookieSaved = document.cookie.split(';').some(function (value) {
    return value.trim() === storageKey + '=1';
  });
  excluded = excluded || cookieSaved;
  saved = saved || cookieSaved;
  window['ga-disable-' + measurementId] = excluded;

  document.addEventListener('DOMContentLoaded', function () {
    var status = document.getElementById('analytics-status');
    if (status && excluded) {
      status.hidden = false;
      status.textContent = saved
        ? 'Your visits in this browser are excluded from Google Analytics. Repeat this setup after clearing site data.'
        : 'Analytics is off for this page, but this browser blocked saving your preference. Allow site storage and reopen the exclusion link.';
    } else if (status && preference === 'on') {
      status.hidden = false;
      status.textContent = 'Google Analytics is enabled again in this browser.';
    }
  });
  if (excluded) return;

  function startTag(settings) {
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag('js', new Date());
    if (settings) window.gtag('config', measurementId, settings);
    else window.gtag('config', measurementId);
    var tag = document.createElement('script');
    tag.async = true;
    tag.src = 'https://www.googletagmanager.com/gtag/js?id=' + measurementId;
    document.head.appendChild(tag);
  }

  function referrerOrigin() {
    try {
      var url = new URL(document.referrer);
      if (['https:', 'http:'].includes(url.protocol)) return url.origin + '/';
    } catch { /* No referrer on direct visits. */ }
    return '';
  }

  if (/^\/(regional|amateur)(\/|$)/.test(pageUrl.pathname)) {
    // The server identifies public content. Never infer IDs from private URLs or form data.
    document.addEventListener('DOMContentLoaded', trackRegionalPage);
    return;
  }
  startTag();

  function trackArticle(event) {
    if (event.type === 'auxclick' && event.button !== 1) return;
    var article = event.target.closest('a[data-article-category]');
    if (!article) return;
    var destination = new URL(article.href, window.location.href);
    if (destination.protocol !== 'https:' && destination.protocol !== 'http:') return;
    var parameters = {
      send_to: measurementId,
      article_title: article.textContent.trim().slice(0, 100),
      article_category: article.dataset.articleCategory,
      link_url: destination.href,
      link_domain: destination.hostname
    };
    // Let normal navigation proceed after dispatch, even when Analytics is blocked.
    if (event.type === 'click' && event.button === 0 && !event.ctrlKey &&
        !event.metaKey && !event.shiftKey && !event.altKey &&
        (!article.target || article.target === '_self') && !event.defaultPrevented) {
      event.preventDefault();
      var navigated = false;
      function navigate() {
        if (navigated) return;
        navigated = true;
        window.location.assign(destination.href);
      }
      parameters.event_callback = navigate;
      parameters.event_timeout = 300;
      window.setTimeout(navigate, 350);
    }
    window.gtag('event', 'article_click', parameters);
  }
  document.addEventListener('click', trackArticle);
  document.addEventListener('auxclick', trackArticle);

  function trackRegionalPage() {
    const main = document.querySelector('main[data-regional-page]');
    if (!main) return;
    const page = main.dataset.regionalPage;
    const stateNames = JSON.parse(document.querySelector('meta[name="hf-regional-states"]')?.content || '{}');
    const state = Object.hasOwn(stateNames, main.dataset.regionalState) ? main.dataset.regionalState : null;
    let sport = main.dataset.sport;
    if (page === 'calendar') {
      const selected = main.querySelector('[data-calendar-sport][aria-current="page"]');
      if (selected) sport = selected.dataset.calendarSport;
    }
    const sports = ['mma', 'boxing'];
    const statePage = page === 'state' && state && [...sports, 'all'].includes(sport);
    const sheet = page === 'fight_sheet' && sport === 'regional';
    const atlas = page === 'map' && sport === 'regional';
    if (!statePage && !atlas && !sheet && (!['calendar', 'event', 'article', 'interview', 'poll'].includes(page) || !sports.includes(sport))) return;

    function publicSlug(value) {
      return typeof value === 'string' && /^[a-z0-9][a-z0-9-]*$/i.test(value);
    }
    const eventSlug = main.dataset.eventSlug;
    const storySlug = main.dataset.storySlug;
    const pollKey = main.dataset.pollKey;
    if (page === 'poll' && !/^[a-f0-9]{24}$/.test(pollKey || '')) return;
    if (sheet && !/^\d{4}-\d{2}-\d{2}$/.test(storySlug || '')) return;
    if (!statePage && !atlas && !sheet && page !== 'calendar' && !publicSlug(eventSlug)) return;
    if (page === 'article' && !publicSlug(storySlug)) return;
    if (page === 'interview' && !/^[a-f0-9]{24}$/.test(storySlug || '')) return;

    function context() {
      const fields = {regional_page: page, regional_sport: sport};
      let path = '/regional/' + sport;
      if (atlas) {
        path = '/regional';
      } else if (statePage) {
        path = '/regional/states/' + state + (sport === 'all' ? '' : '?sport=' + sport);
      } else if (sheet) {
        path = '/regional/friday/' + storySlug;
        fields.story_slug = storySlug;
      } else if (page === 'interview' && eventSlug === 'standalone') {
        path = '/regional';
      } else if (page !== 'calendar') {
        fields.event_slug = eventSlug.slice(0, 100);
        path = '/regional/events/' + eventSlug;
      }
      if (page === 'article' || page === 'interview') {
        fields.story_slug = storySlug.slice(0, 100);
        path += (page === 'article' ? '/stories/' : '/interviews/id/') + storySlug;
      }
      if (page === 'poll') path += '/picks/' + pollKey;
      if (state) {
        fields.regional_state = state;
        if (page === 'calendar' && state !== 'ca') path += '?state=' + state;
      }
      fields.page_location = pageUrl.origin + path;
      fields.page_title = atlas ? 'Regional Fight Map' : [stateNames[state], 'Regional', sport.toUpperCase(), page].filter(Boolean).join(' ');
      return fields;
    }
    function send(name, fields) {
      window.gtag('event', name, Object.assign({send_to: measurementId}, context(), fields));
    }
    const shareRoles = ['reader', 'fighter', 'promoter', 'gym'];
    const validShareId = value => typeof value === 'string' &&
      /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/.test(value);
    const params = pageUrl.searchParams;
    const campaign = params.get('utm_campaign');
    const source = params.get('utm_source');
    const medium = params.get('utm_medium');
    const role = params.get('utm_content');
    const shareId = params.get('utm_id');
    const copiedLink = campaign === 'regional_share' && source === 'hotdog_share' && medium === 'shared_link';
    const outreachLink = campaign === 'regional_outreach' &&
      ['regional_outreach', 'instagram', 'facebook', 'email'].includes(source) &&
      ['dm', 'email', 'social'].includes(medium);
    const referrer = referrerOrigin();
    const referrerHost = referrer ? new URL(referrer).hostname : '';
    const externalReferrer = referrerHost && !['hotdogfighting.com', 'www.hotdogfighting.com', pageUrl.hostname].includes(referrerHost)
      ? referrerHost.slice(0, 100) : '';
    const campaignFields = {};
    if (copiedLink || outreachLink) {
      campaignFields.campaign_name = campaign;
      campaignFields.campaign_source = copiedLink && externalReferrer ? externalReferrer : source;
      campaignFields.campaign_medium = medium;
      if (shareRoles.includes(role)) campaignFields.campaign_content = role;
      if (copiedLink && validShareId(shareId)) campaignFields.campaign_id = shareId;
    }
    // Keep only the referring site. Paths can include private desk or invite credentials.
    startTag(Object.assign({page_referrer: referrer}, context(), campaignFields));
    send('regional_view', {view_method: 'load'});
    if (copiedLink || outreachLink) {
      send('regional_share_visit', {
        share_campaign: campaign,
        share_role: campaignFields.campaign_content || 'unknown',
        share_referrer: externalReferrer || 'unknown',
        ...(campaignFields.campaign_id ? {share_id: campaignFields.campaign_id} : {})
      });
    }

    document.addEventListener('hotdog:regional-sport', event => {
      const detail = event.detail;
      if ((!statePage && page !== 'calendar') || !detail || (!sports.includes(detail.sport) && !(statePage && detail.sport === 'all')) ||
          !['click', 'history'].includes(detail.method) || detail.sport === sport) return;
      const previous = sport;
      sport = detail.sport;
      // GA's enhanced measurement may already send a history page_view. Count
      // Regional calendar views explicitly under our own event, independent of that setting.
      window.gtag('config', measurementId, Object.assign({update: true, send_page_view: false}, context()));
      send('regional_sport_switch', {previous_sport: previous, switch_method: detail.method});
      send('regional_view', {view_method: detail.method});
    });

    function targetFields(element, includeStory) {
      const fields = {};
      const eventCard = element.closest('[data-event-slug]');
      const storyCard = element.closest('[data-story-slug]');
      if (eventCard && eventCard.dataset.eventSlug !== 'standalone' && publicSlug(eventCard.dataset.eventSlug)) {
        fields.target_event_slug = eventCard.dataset.eventSlug.slice(0, 100);
      }
      if (includeStory && storyCard && publicSlug(storyCard.dataset.storySlug)) {
        fields.target_story_slug = storyCard.dataset.storySlug.slice(0, 100);
      }
      return fields;
    }
    const actions = ['open_state', 'open_event', 'open_article', 'open_interview', 'open_fight_sheet', 'open_poll', 'official_card', 'ticket_click', 'jump_section',
      'site_navigation', 'comment_page'];
    const sections = ['navigation', 'masthead', 'interviews', 'upcoming', 'past', 'discussion',
      'coverage', 'lineup', 'event_details'];
    function trackLink(event) {
      if (event.button !== (event.type === 'auxclick' ? 1 : 0)) return;
      const link = event.target.closest('a[data-regional-action]');
      if (!link || !actions.includes(link.dataset.regionalAction)) return;
      const action = link.dataset.regionalAction;
      const fields = ['open_event', 'open_article', 'open_interview', 'open_poll', 'official_card', 'ticket_click'].includes(action)
        ? targetFields(link, action === 'open_article' || action === 'open_interview') : {};
      if (action === 'open_state' && Object.hasOwn(stateNames, link.dataset.pick)) {
        fields.target_state = link.dataset.pick;
      }
      const section = link.closest('[data-regional-section]')?.dataset.regionalSection;
      if (sections.includes(section)) fields.regional_section = section;
      if (['newer', 'older'].includes(link.dataset.direction)) fields.direction = link.dataset.direction;
      if (['home', 'fight_news', 'mma', 'boxing', 'regional', 'back'].includes(link.dataset.destination)) {
        fields.destination = link.dataset.destination;
      }
      send('regional_' + action, fields);
    }
    document.addEventListener('click', trackLink);
    document.addEventListener('auxclick', trackLink);
    document.addEventListener('hotdog:regional-share', event => {
      const control = event.target.closest('[data-share-path]');
      const result = event.detail?.result;
      if (control && ['copied', 'fallback'].includes(result)) {
        const fields = Object.assign(targetFields(control, true), {share_result: result});
        if (shareRoles.includes(event.detail.shareRole)) fields.share_role = event.detail.shareRole;
        if (validShareId(event.detail.shareId)) fields.share_id = event.detail.shareId;
        send('regional_share', fields);
      }
    });

    const form = main.querySelector('.discussion-form');
    if (form) {
      form.addEventListener('input', () => send('regional_comment_start'), {once: true});
      form.addEventListener('submit', () => send('regional_comment_submit'));
    }
    const result = main.querySelector('[data-comment-result]')?.dataset.commentResult;
    if (['posted', 'duplicate', 'expired', 'invalid', 'rate_limited', 'unavailable', 'form_reused'].includes(result)) {
      send('regional_comment_result', {comment_result: result});
    }
    const board = main.querySelector('#discussion');
    if (board && window.IntersectionObserver) {
      let intersecting = false;
      let seen = false;
      function recordBoardView() {
        if (!seen && !document.hidden && intersecting) {
          seen = true;
          send('regional_board_view');
          observer.disconnect();
          document.removeEventListener('visibilitychange', recordBoardView);
        }
      }
      const observer = new window.IntersectionObserver(entries => {
        const entry = entries[entries.length - 1];
        intersecting = entry.isIntersecting && entry.intersectionRect.height > 0;
        recordBoardView();
      });
      document.addEventListener('visibilitychange', recordBoardView);
      observer.observe(board);
    }

    function milestones(name) {
      let next = 0;
      const thresholds = [50, 90];
      return percent => {
        while (next < thresholds.length && percent >= thresholds[next]) {
          send(name, {percent_scrolled: thresholds[next++]});
        }
      };
    }
    const lineup = main.querySelector('.lineup-scroll');
    if (lineup) {
      const reached = milestones('regional_lineup_scroll');
      lineup.addEventListener('scroll', () => {
        const range = lineup.scrollHeight - lineup.clientHeight;
        if (range > 0) reached(100 * lineup.scrollTop / range);
      }, {passive: true});
    }
    const prose = main.querySelector('.story-prose');
    if (prose) {
      const reached = milestones('regional_read_depth');
      let pending = false;
      function measure() {
        pending = false;
        if (document.hidden) return;
        const rect = prose.getBoundingClientRect();
        if (rect.height > 0 && rect.bottom > 0 && rect.top < window.innerHeight) {
          reached(100 * (window.innerHeight - rect.top) / rect.height);
        }
      }
      function schedule() {
        if (!pending) {
          pending = true;
          window.requestAnimationFrame(measure);
        }
      }
      window.addEventListener('scroll', schedule, {passive: true});
      window.addEventListener('resize', schedule);
      document.addEventListener('visibilitychange', schedule);
      measure();
    }
  }
}());
