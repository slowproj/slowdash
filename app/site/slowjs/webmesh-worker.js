// webmesh-worker.js //
// Share one HTTP/1.1 event stream per SlowDash installation and browser profile.


const baseUrl = new URL('../', self.location.href);
let sse, clientId;
let registerTimer = null, status='unconnected';
const activeTopics = new Set();
const clients = new Map();   //  port-> Set[topics]


function client_console(level, ...args) {
    (console[level] ?? console.log)(...args);
    for (const port of clients.keys()) {
        port.postMessage({ type: 'log', level: level, args: args.map(String) });
    }
}


// The server supports only whole-client unsubscription. Re-register when
// the last listener for a topic leaves, coalescing rapid panel changes.
let pruneTimer;
function prune() {
    clearTimeout(pruneTimer);
    pruneTimer = setTimeout(() => {
        if (! sse || ! clientId) {
            return;
        }
        for (const topic of activeTopics) {
            if ([...clients.values()].some(set => set.has(topic))) {
                continue;
            }
            sse.close();
            sse = null;
            clientId = null;
            sendAll('disconnected');
            openStream();
            break;
        }
    }, 1000);
}


function sendAll(type) {
    for (const port of clients.keys()) {
        port.postMessage({type});
    }
}


async function subscribe(topic) {
    if (! clientId || activeTopics.has(topic)) {
        return;
    }
    
    const current = clientId;
    activeTopics.add(topic);
    
    try {
        const response = await fetch(new URL('api/webmesh/subscribe', baseUrl), {
            method: 'POST',
            headers: {'Content-Type':'application/json'},
            body: JSON.stringify({client_id:current, topic})
        });
        if (!response.ok) {
            throw Error(response.statusText);
        }
        const reply = await response.json();
        if (reply.status !== 'ok') {
            client_console('error', 'SlowDash subscription rejected', topic, reply.message);
            if (current === clientId) {
                activeTopics.delete(topic);
            }
        }
    }
    catch (err) {
        if (current !== clientId) {
            return;
        }
        activeTopics.delete(topic);
        client_console('error', 'SlowDash subscription failed', topic, err);
        
        setTimeout(
            () => {
                if ([...clients.values()].some(set => set.has(topic))) {
                    subscribe(topic);
                }
            },
            5000
        );
    }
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
        activeTopics.clear();
        
        for (const topics of clients.values()) {
            topics.forEach(subscribe);
        }
        
        status = 'connected';
        sendAll('connected');
    });
    
    sse.onmessage = e => {
        if (sse !== source) return;
        clearTimeout(registerTimer);
        registerTimer = null;
        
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


self.onconnect = ({ports:[port]}) => {
    const topics = new Set();
    clients.set(port, topics);

    if (! sse) {
        openStream();
    }
    if (status === 'timeout') {
        port.postMessage({type:'timeout'});
    }
    if (clientId) {
        port.postMessage({type:'connected'});
    }
    
    port.onmessage = ({data}) => {
        if (data === 'close') {
            clients.delete(port);
            port.close();
            prune();
            
            if (! clients.size) {
                clearTimeout(registerTimer);
                registerTimer = null;
                if (sse) {
                    sse.close();
                    sse = null;
                }
                clientId = null;
                activeTopics.clear();
            }
        }
        else if (data === 'clear') {
            topics.clear();
            prune();
        }
        else {
            for (const topic of data) {
                topics.add(topic);
                subscribe(topic);
            }
        }
    };
};
