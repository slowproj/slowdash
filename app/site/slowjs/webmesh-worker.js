// webmesh.js //
// Share one HTTP/1.1 event stream per SlowDash installation and browser profile.


const clients = new Map();
const base = new URL('../', self.location.href);
let stream, id;
const active = new Set();


// The server supports only whole-client unsubscription. Re-register when
// the last listener for a topic leaves, coalescing rapid panel changes.
let pruneTimer;
function prune() {
    clearTimeout(pruneTimer);
    pruneTimer = setTimeout(() => {
        if (!stream || !id) {
            return;
        }
        for (const topic of active) {
            if ([...clients.values()].some(set => set.has(topic))) continue;
            stream.close();
            stream = id = null;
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
    if (!id || active.has(topic)) {
        return;
    }
    
    const current = id;
    active.add(topic);
    
    try {
        const response = await fetch(new URL('api/webmesh/subscribe', base), {
            method: 'POST',
            headers: {'Content-Type':'application/json'},
            body: JSON.stringify({client_id:current, topic})
        });
        if (!response.ok) {
            throw Error(response.statusText);
        }
        const reply = await response.json();
        if (reply.status !== 'ok') {
            console.error('SlowDash subscription rejected', topic, reply.message);
            if (current === id) {
                active.delete(topic);
            }
        }
    }
    catch (err) {
        if (current !== id) {
            return;
        }
        active.delete(topic);
        console.error('SlowDash subscription failed', topic, err);
        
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
    const source = stream = new EventSource(new URL('event/webmesh/attach', base));
    
    source.addEventListener('register', e => {
        if (stream !== source) {
            return;
        }
        id = JSON.parse(e.data).client_id;
        active.clear();
        
        for (const topics of clients.values()) {
            topics.forEach(subscribe);
        }
        sendAll('connected');
    });
    
    source.onmessage = e => {
        if (stream !== source) {
            return;
        }
        
        // The body may contain non-standard NaN values. Decode only the topic.
        const match = e.data.match(/"subscribed_topic"\s*:\s*("(?:[^"\\]|\\.)*")/);
        if (!match) {
            return;
        }
        const topic = JSON.parse(match[1]);
        for (const [port, topics] of clients) {
            if (topics.has(topic)) {
                port.postMessage({type:'message', data:e.data});
            }
        }
    };
    
    source.onerror = () => {
        if (stream !== source) {
            return;
        }
        stream.close();
        stream = id = null;
        sendAll('disconnected');
        setTimeout(
            () => { if (clients.size && !stream) openStream(); },
            1500)
        ;
    };
}


self.onconnect = ({ports:[port]}) => {
    const topics = new Set();
    clients.set(port, topics);
    
    if (! stream) {
        openStream();
    }
    if (id) {
        port.postMessage({type:'connected'});
    }
    
    port.onmessage = ({data}) => {
        if (data === 'close') {
            clients.delete(port);
            port.close();
            prune();
            if (!clients.size && stream) {
                stream.close();
                stream = id = null;
                active.clear();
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
