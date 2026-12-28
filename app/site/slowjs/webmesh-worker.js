// webmesh-worker.js //
// Share one HTTP/1.1 event stream per SlowDash installation and browser profile.


const baseUrl = new URL('../', self.location.href);
let sse, clientId;
let registerTimer = null, status='unconnected';
const clients = new Map();   //  port-> Set[topics]


function client_console(level, ...args) {
    (console[level] ?? console.log)(...args);
    for (const port of clients.keys()) {
        port.postMessage({ type: 'log', level: level, args: args.map(String) });
    }
}


function topic_console(topic, level, ...args) {
    // log only to the tabs that requested the topic
    (console[level] ?? console.log)(...args);
    for (const [port, topics] of clients) {
        if (topics.has(topic)) {
            port.postMessage({ type: 'log', level: level, args: args.map(String) });
        }
    }
}


function sendAll(type) {
    for (const port of clients.keys()) {
        port.postMessage({type});
    }
}



//// Subscription Reconciliation ////
//
// "requested" (the union of the topics of all the tabs) is the desired state, and
// "subscribedTopics" (confirmed by the server for the current clientId) is the actual state.
// reconcile() repeatedly closes the gap, one request at a time, so that racing
// subscribe/unsubscribe requests (e.g., a tab closed while another tab opens the same topic)
// always settle to the desired state. Additions are made immediately; removals are
// delayed a little, because a reconfiguring tab sends "clear" and then the new topic list.

const subscribedTopics = new Set();   // confirmed by the server, for the current clientId
// A failed POST may already have changed the server. Repeat the operation
// matching the latest request, even if the last confirmed state matched it.
const uncertainTopics = new Set();
let pendingPost = null;
const rejectedTopics = new Set();     // rejected by the server, not retried for the current clientId
let isReconciling = false, isDirty = false;
let isRemovalDue = false, removalTimer = null, retryTimer = null;


function requestedTopics() {
    const requested = new Set();
    for (const topics of clients.values()) {
        topics.forEach(topic => requested.add(topic));
    }
    return requested;
}


function isRequested(topic) {
    for (const topics of clients.values()) {
        if (topics.has(topic)) return true;
    }
    return false;
}


async function post(path, doc) {
    // returns: 'ok', 'rejected', or 'failed' (to be retried)
    const controller = new AbortController();
    pendingPost = controller;    // reconcile issues only one POST at a time
    const timer = setTimeout(() => controller.abort(), 10000);
    try {
        const response = await fetch(new URL(path, baseUrl), {
            method: 'POST',
            signal: controller.signal,
            headers: {'Content-Type':'application/json'},
            body: JSON.stringify(doc),
        });
        if (! response.ok) {
            return [ 'failed', response.statusText ];
        }
        const reply = await response.json();
        if (reply.status !== 'ok') {
            return [ 'rejected', reply.message ];
        }
        return [ 'ok', null ];
    }
    catch (err) {
        return [ 'failed', err ];
    }
    finally {
        clearTimeout(timer);
        pendingPost = null;
    }
}


function scheduleRetry() {
    if (retryTimer == null) {
        retryTimer = setTimeout(() => {
            retryTimer = null;
            isRemovalDue = true;
            reconcile();
        }, 5000);
    }
}


function scheduleRemoval(delay=500) {
    clearTimeout(removalTimer);
    removalTimer = setTimeout(() => {
        removalTimer = null;
        isRemovalDue = true;
        reconcile();
    }, delay);
}


async function reconcile() {
    if (isReconciling) {
        isDirty = true;
        return;
    }
    isReconciling = true;

    try {
        do {
            isDirty = false;
            if (! clientId) {
                break;    // will be called again on "register"
            }
            const current = clientId;
            const requested = requestedTopics();
            const doRemoval = isRemovalDue;
            isRemovalDue = false;

            for (const topic of rejectedTopics) {
                if (! requested.has(topic)) {
                    rejectedTopics.delete(topic);   // allow a retry if requested again later
                }
            }

            for (const topic of requested) {
                if (current !== clientId) break;
                if (! isRequested(topic)) continue;    // removed while waiting for a POST
                if (subscribedTopics.has(topic) || rejectedTopics.has(topic)) continue;

                const [ result, reason ] = await post('api/webmesh/subscribe', {client_id:current, topic});
                if (current !== clientId) break;
                if (result === 'ok') {
                    uncertainTopics.delete(topic);
                    subscribedTopics.add(topic);
                }
                else if (result === 'rejected') {
                    uncertainTopics.delete(topic);
                    rejectedTopics.add(topic);
                    topic_console(topic, 'error', 'SlowDash subscription rejected', topic, reason);
                }
                else {
                    uncertainTopics.add(topic);
                    topic_console(topic, 'error', 'SlowDash subscription failed', topic, reason);
                    scheduleRetry();
                }
            }

            if (! doRemoval) {
                continue;
            }
            for (const topic of [...subscribedTopics, ...uncertainTopics]) {
                if (current !== clientId) break;
                if (isRequested(topic)) continue;    // re-requested meanwhile

                const [ result, reason ] = await post('api/webmesh/unsubscribe', {client_id:current, topic});
                if (current !== clientId) break;
                subscribedTopics.delete(topic);
                if (result === 'failed') {
                    uncertainTopics.add(topic);
                    client_console('warn', 'SlowDash unsubscription failed', topic, reason);
                    scheduleRetry();   // unneeded messages are filtered out until then
                }
                else {
                    // the server does not reject unsubscription except for a missing client-id
                    uncertainTopics.delete(topic);
                }
            }
        } while (isDirty);
    }
    finally {
        isReconciling = false;
    }
}



//// Event Stream ////

function resetSubscriptions() {
    pendingPost?.abort();
    clearTimeout(removalTimer);
    clearTimeout(retryTimer);
    removalTimer = retryTimer = null;
    isRemovalDue = false;
    subscribedTopics.clear();
    uncertainTopics.clear();
    rejectedTopics.clear();
}


function openStream() {
    let source;
    try {
        source = sse = new EventSource(new URL('event/webmesh/attach', baseUrl));
        status = 'connecting';
    }
    catch(error) {
        sse?.close();
        sse = null;
        clientId = null;
        client_console('error', 'SSE setup error: ' + String(error));
        client_console('log', 'Data streaming is disabled.');
        status = 'timeout';
        sendAll('timeout');
        return;
    }

    if (registerTimer == null) {
        registerTimer = setTimeout(() => {
            registerTimer = null;
            if (clientId == null) {
                status = 'timeout';
                sendAll('timeout');
            }
        }, 10000);
    }

    sse.addEventListener('register', e => {
        if (sse !== source) return;
        clearTimeout(registerTimer);
        registerTimer = null;

        clientId = JSON.parse(e.data).client_id;
        resetSubscriptions();

        status = 'connected';
        sendAll('connected');
        reconcile();
    });

    sse.onmessage = e => {
        if (sse !== source) return;

        // The body may contain non-standard NaN values. Decode only the topic.
        const match = e.data.match(/"subscribed_topic"\s*:\s*("(?:[^"\\]|\\.)*")/);
        if (! match) {
            return;
        }
        const topic = JSON.parse(match[1]);
        for (const [port, topics] of clients) {
            if (topics.has(topic)) {
                port.postMessage({type:'message', data:e.data});
            }
        }
    };

    sse.onerror = () => {
        if (sse !== source) return;

        sse.close();
        sse = null;
        clientId = null;
        resetSubscriptions();
        status = 'disconnected';
        sendAll('disconnected');

        setTimeout(
            () => {
                if (clients.size && ! sse) {
                    openStream();
                }
            },
            1500
        );
    };
}


function closeStream() {
    clearTimeout(registerTimer);
    registerTimer = null;
    if (sse) {
        sse.close();
        sse = null;
    }
    clientId = null;
    resetSubscriptions();
    status = 'unconnected';
}



//// Tabs ////

self.onconnect = ({ports:[port]}) => {
    const topics = new Set();
    clients.set(port, topics);

    if (! sse) {
        openStream();
    }
    else if (status === 'timeout') {
        port.postMessage({type:'timeout'});
    }
    else if (clientId) {
        port.postMessage({type:'connected'});
    }

    port.onmessage = ({data}) => {
        if (data === 'close') {
            clients.delete(port);
            port.close();
            if (! clients.size) {
                closeStream();   // the server removes all the subscriptions of the client
            }
            else {
                scheduleRemoval();
            }
        }
        else if (data === 'clear') {
            topics.clear();
            scheduleRemoval();
        }
        else {
            for (const topic of data) {
                topics.add(topic);
            }
            reconcile();
        }
    };
};
