// Website Analytics Pro - Tracking Script
(function() {
    'use strict';
    
    // Configuration
    const config = {
        endpoint: 'http://localhost:5000/track/',
        sessionTimeout: 30 * 60 * 1000, // 30 minutes
        heartbeatInterval: 30 * 1000,   // 30 seconds
        trackClicks: true,
        trackForms: true
    };
    
    // State
    let sessionId = getSessionId();
    let visitorId = getVisitorId();
    let currentUrl = window.location.href;
    let currentTitle = document.title;
    let pageStartTime = Date.now();
    let heartbeatInterval;
    
    // Initialize
    function init() {
        if (!window.wa || !window.wa.trackingCode) {
            console.warn('Website Analytics: No tracking code found');
            return;
        }
        
        trackPageView();
        startHeartbeat();
        
        if (config.trackClicks) trackClicks();
        if (config.trackForms) trackForms();
        
        // Track beforeunload for session duration
        window.addEventListener('beforeunload', trackPageExit);
        
        console.log('Website Analytics: Tracking initialized');
    }
    
    // Track page view
    function trackPageView() {
        const data = {
            session_id: sessionId,
            visitor_id: visitorId,
            url: currentUrl,
            title: currentTitle,
            referrer: document.referrer,
            user_agent: navigator.userAgent,
            screen_resolution: `${screen.width}x${screen.height}`,
            language: navigator.language,
            time_on_page: 0
        };
        
        // Get approximate location from IP
        getLocation().then(location => {
            if (location) {
                data.country = location.country;
                data.city = location.city;
                data.region = location.region;
            }
            
            sendData(data);
        }).catch(() => {
            sendData(data);
        });
    }
    
    // Track page exit and time on page
    function trackPageExit() {
        const timeOnPage = Math.round((Date.now() - pageStartTime) / 1000);
        
        const data = {
            session_id: sessionId,
            visitor_id: visitorId,
            url: currentUrl,
            title: currentTitle,
            time_on_page: timeOnPage
        };
        
        // Send beacon for reliable delivery
        navigator.sendBeacon ? 
            navigator.sendBeacon(`${config.endpoint}${window.wa.trackingCode}`, JSON.stringify(data)) :
            sendData(data, true); // Sync request for older browsers
    }
    
    // Heartbeat to keep session alive
    function startHeartbeat() {
        heartbeatInterval = setInterval(() => {
            const data = {
                session_id: sessionId,
                visitor_id: visitorId,
                url: currentUrl,
                title: currentTitle,
                heartbeat: true
            };
            sendData(data);
        }, config.heartbeatInterval);
    }
    
    // Track clicks
    function trackClicks() {
        document.addEventListener('click', function(e) {
            const target = e.target;
            const text = target.textContent?.trim().substring(0, 100);
            const selector = getSelector(target);
            
            const data = {
                session_id: sessionId,
                visitor_id: visitorId,
                url: currentUrl,
                event_type: 'click',
                element: selector,
                event_value: text
            };
            
            sendData(data);
        });
    }
    
    // Track form submissions
    function trackForms() {
        document.addEventListener('submit', function(e) {
            const form = e.target;
            const formId = form.id || form.name || 'unknown';
            
            const data = {
                session_id: sessionId,
                visitor_id: visitorId,
                url: currentUrl,
                event_type: 'form_submit',
                element: formId,
                event_value: formId
            };
            
            sendData(data);
        });
    }
    
    // Get visitor location (approximate)
    function getLocation() {
        return fetch('http://ip-api.com/json/')
            .then(response => response.json())
            .then(data => {
                if (data.status === 'success') {
                    return {
                        country: data.country,
                        city: data.city,
                        region: data.regionName
                    };
                }
                return null;
            })
            .catch(() => null);
    }
    
    // Send data to analytics server
    function sendData(data, sync = false) {
        const xhr = new XMLHttpRequest();
        const url = `${config.endpoint}${window.wa.trackingCode}`;
        
        xhr.open('POST', url, !sync);
        xhr.setRequestHeader('Content-Type', 'application/json');
        
        xhr.onreadystatechange = function() {
            if (xhr.readyState === 4 && xhr.status === 200) {
                const response = JSON.parse(xhr.responseText);
                if (response.session_id) {
                    sessionId = response.session_id;
                    setSessionId(sessionId);
                }
            }
        };
        
        xhr.send(JSON.stringify(data));
    }
    
    // Utility functions
    function getSessionId() {
        return localStorage.getItem('wa_session_id') || 
               sessionStorage.getItem('wa_session_id') || 
               generateId();
    }
    
    function setSessionId(id) {
        localStorage.setItem('wa_session_id', id);
    }
    
    function getVisitorId() {
        let id = localStorage.getItem('wa_visitor_id');
        if (!id) {
            id = generateId();
            localStorage.setItem('wa_visitor_id', id);
        }
        return id;
    }
    
    function generateId() {
        return 'wa_' + Math.random().toString(36).substr(2, 9) + 
               '_' + Date.now().toString(36);
    }
    
    function getSelector(element) {
        if (element.id) return '#' + element.id;
        if (element.className) return '.' + element.className.split(' ')[0];
        return element.tagName.toLowerCase();
    }
    
    // Start tracking
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
    
    // Public API
    window.wa = window.wa || {};
    window.wa.trackEvent = function(eventType, eventValue, element) {
        const data = {
            session_id: sessionId,
            visitor_id: visitorId,
            url: currentUrl,
            event_type: eventType,
            event_value: eventValue,
            element: element
        };
        sendData(data);
    };
    
})();