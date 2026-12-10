// DrugLens AI — tiny LOCAL persistence bridge.
// Reads/stores one sessionStorage entry ("druglens_state_v1") so small inputs
// survive a refresh and are wiped when the tab closes. No CDN, no internet.
//
// Design note (honest): sessionStorage survives a refresh and is wiped when
// the tab is closed. Some browsers can restore a recently closed tab and bring
// sessionStorage back with it; the app does not depend on that.

(function () {
  'use strict';
  var TOPIC = 'druglens_state_v1';
  var READY = false;

  // ---- helpers ----
  function read() {
    try {
      var raw = sessionStorage.getItem(TOPIC);
      if (!raw) return {};
      var parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== 'object') return {};
      var out = {};
      for (var k in parsed) {
        if (Object.prototype.hasOwnProperty.call(parsed, k)) {
          out[k] = parsed[k];
        }
      }
      return out;
    } catch (e) {
      return {};
    }
  }

  function save(raw) {
    try {
      var obj = JSON.parse(raw);
      if (!obj || typeof obj !== 'object') return;
      var clean = {};
      var allowed = [
        'page','dark_mode','presentation',
        'analyzer_method','analyzer_name','analyzer_smiles','analyzer_example',
        'compare_names','compare_custom',
        'batch_csv','batch_pasted','batch_sort','batch_order','tox_endpoint',
        'perf_model','perf_split',
        'lab_tool','lab_formula','lab_c1','lab_v1','lab_c2','lab_v2',
        'lab_c_unit','lab_v_unit','lab_molarity','lab_volume','lab_mass',
      ];
      for (var i = 0; i < allowed.length; i++) {
        var k = allowed[i];
        if (Object.prototype.hasOwnProperty.call(obj, k)) {
          clean[k] = obj[k];
        }
      }
      sessionStorage.setItem(TOPIC, JSON.stringify(clean));
    } catch (e) {
      // Quiet failure: the app still works without this.
    }
  }

  function notify(parent) {
    try {
      parent.postMessage({
        type: 'streamlit-component-message',
        event_name: 'dl-persist',
        payload: {}
      }, '*');
    } catch (e) {
      // ignore
    }
  }

  // ---- when Streamlit loads the iframe, post the loaded state back ----
  // We use the Streamlit component message bus by listening for a postMessage
  // from the Streamlit frontend, then replying with our loaded state.
  window.addEventListener('message', function (event) {
    try {
      var data = event.data;
      if (!data || typeof data !== 'object') return;
      // Streamlit component iframes receive a 'init' handshake from the frontend.
      if (data.event_name === 'streamlit:init') {
        var loaded = read();
        // Send loaded state back via the same message channel the frontend uses.
        parent.postMessage({
          type: 'streamlit-component-message',
          event_name: 'dl-persist-load',
          payload: loaded
        }, '*');
        READY = true;
      }
      if (data.event_name === 'dl-persist-save' && typeof data.payload === 'string') {
        save(data.payload);
      }
    } catch (e) {
      // ignore
    }
  });

  // Also expose a global so the Streamlit frontend can call us directly if
  // it discovers the iframe's window.
  window.dlPersist = {
    load: read,
    save: save,
    ready: function () { return READY; }
  };

  // When the iframe is first parsed, try an immediate load push in case the
  // frontend reads window.dlPersist.load directly.
  if (document.readyState === 'complete' || document.readyState === 'interactive') {
    // nothing extra to do; the global is already there.
  }
})();
