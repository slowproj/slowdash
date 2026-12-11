// panel-task.mjs //
// Created by Sanshiro Enomoto on 4 July 2026

export { TaskPanel, LogPanel };


import { JG as $, JGDateTime } from './jagaimo/jagaimo.mjs';
import { JGIndicatorWidget } from './jagaimo/jagawidgets.mjs';
import { Panel } from './panel.mjs';


class TaskPanel extends Panel {
    static describe() {
        return { type: 'task', label: '' };
    }

    
    static buildConstructRows(table, on_done=config=>{}) {
    }

    
    constructor(div, style={}) {
        super(div, style);
        this._isSecure = false;
        
        this.frameDiv = $('<div>').appendTo(div);        
        this.titleDiv = $('<div>').appendTo(this.frameDiv);
        this.contentDiv = $('<div>').appendTo(this.frameDiv);
        this.tableDiv = $('<div>').appendTo(this.contentDiv);
        this.consoleDiv = $('<div>').appendTo(this.contentDiv);
        
        this.table = $('<table>').appendTo(this.tableDiv);
        this.table.html('<tr><td></td></tr><tr><td>loading task list...</td></tr>');
        this.indicator = new JGIndicatorWidget($('<div>').appendTo(div));

        this._consoleLines = [];
        
        this.frameDiv.css({
            width:'calc(100% - 44px)',
            height:'calc(100% - 44px)',
            margin: '10px 10px 10px 10px',
            padding:'10px',
            border: '',
            'border-radius': '5px',
            overflow:'auto',
        });
        this.titleDiv.css({
            width:'calc(100% - 10px)',
            'font-family': 'sans-serif',
            'font-size': '20px',
            'font-weight': 'normal',
            'margin': '0',
            'margin-bottom': '10px',
            'white-space': 'nowrap',
            'overflow': 'hidden',
        });
        this.contentDiv.css({
            position: 'relative',
            width:'100%',
            height:'calc(100% - 10px - 30px)',
            margin: 0,
            padding:0,
            overflow:'hidden',
        });
        this.tableDiv.css({
            position: 'relative',
            width:'calc(100% - 14px)',
            height:'calc(60% - 5px)',
            margin: 0,
            padding:0,
            overflow:'auto',
        });
        this.table.addClass('sd-data-table').css({
            width: '100%',
            margin: 0,
            padding: 0,
            border: 'none',
        });
        this.consoleDiv.css({
            position: 'relative',
            width:'calc(100% - 14px)',
            height:'calc(40% - 10px)',
            margin: 0,
            padding: '5px',
            overflow:'auto',
            border: 'thin solid gray',
            'border-radius': '5px',
            'white-space': 'pre',
            'font-family': 'monospace',
            'font-size': '100%',
        });
        
        this.titleDiv.html('SlowTasks');
    }

    
    configure(config, options={}, callbacks={}) {
        super.configure(config, options, callbacks);

        const columns = 'STATUS,CONTROL,HEARTBEAT,LIFEEENT,PROCID,MESHID,COMMAND';
        this._columns = (config.columns ?? columns).toUpperCase().split(',').map(s=>s.replace(/[^A-Z]/g, ''));
        this._isSecure = options.is_secure;
        
        this._taskCatalog = null;

        if (config.style?.border != null) {
            this.frameDiv.css({
                'border': config.style.border,
            })
        }
    }


    fillDataRequest(dataRequest) {
        dataRequest.append('@mesh:sd.task.life_event.>');
        dataRequest.append('@mesh:sd.task.heartbeat.>');
        dataRequest.append('@mesh:sd.task.stdout.>');
    }

    
    draw(dataPacket, displayTimeRange=null) {
        if (
            (this._taskCatalog == null)  ||
            ('@mesh:sd.task.life_event.>' in dataPacket) || ('@mesh:sd.task.heartbeat.>' in dataPacket)
        ){
            this._loadTaskList();
        }
        else if ('@mesh:sd.task.stdout.>' in dataPacket) {
            this._handleStdout(dataPacket['@mesh:sd.task.stdout.>']);
        }
    }

    
    async _loadTaskList() {
        let taskList = []; // note that there can exist multiple task instances of a task file
        
        try {
            const response = await fetch('api/task/status');
            const doc = await response.json();
            const now = $.time();

            // do this after the status document, as this.configure() might have been called during await fetch()
            if (this._taskCatalog == null) {
                this._taskCatalog = {};
                try {
                    const response = await fetch('api/task/catalog');
                    const doc = await response.json();
                    for (const [name, params] of Object.entries(doc)) {
                        this._taskCatalog[name] = {
                            file_path: params.file_path,
                            command: params.command,
                            host: params.host ?? '',
                        }
                    }
                }
                catch (e) {
                    console.log("Error on fetching task catalog: ", e);
                }
            }
            
            for (const task of doc) {
                const catalog = this._taskCatalog[task.name];
                const last_event = task.last_life_event.event ?? 'inactive';
                const inactive = ['inactive', 'completed'].includes(last_event);
                const crashed = last_event.endsWith('error') || last_event.endsWith('failed');
                const running = (task.heartbeat_expire >= now - 1);
                const status = inactive ? 'inactive' : (crashed ? 'crashed' : (running ? 'running' : 'ghost'));
                const heartbeat = task.spec ? (task.heartbeat_expire - task.spec.heartbeat_interval) : -1;
                taskList.push({
                    name: task.name,
                    status: status,
                    heartbeat: (heartbeat > 0) ? (new JGDateTime(heartbeat)).asString('%b %d, %H:%M:%S') : '',
                    file_path: catalog ? catalog.file_path : null,
                    command: catalog ? catalog.command : null,
                    host: catalog ? catalog.host : null,
                    proc_id: task.proc_id,
                    mesh_id: task.spec?.mesh_id ?? '',
                    last_event: inactive ? '' : last_event,
                });
            }
        }
        catch (e) {
            console.log("Error on fetching task status: ", e);
        }
        
        this._renderTaskTable(taskList);
    }

    
    async _sendControl(taskname, action, event=null) {
        const url = `./api/task/control/${taskname}`;
        try {
            this.indicator.open("sending command...", "&#x23f3;", event?.clientX ?? null, event?.clientY ?? null);
            let response = await fetch(url, {
                method: 'POST',
                body: `{"action":"${action}"}`
            });
            if (! response.ok) {
                throw new Error(response.status + " " + response.statusText);
            }
            const reply = await response.json();
            if (reply.status != 'ok') {
                this.indicator.close("error: " + (reply.message ?? 'unknown error'), "&#x274c;", 5000);
            }
            else {
                this.indicator.close("ok", "&#x2705;", 1000);
            }
        }
        catch (e) {
            this.indicator.close("error: " + e.message, "&#x274c;", 5000);
        }
    }

    
    _renderTaskTable(taskList) {
        this.table.empty();
        let tr = $('<tr>');
        $('<th>').text("Name").appendTo(tr);
        for (const col of this._columns) {
            if (col === 'STATUS') $('<th>').text("Status").appendTo(tr);
            if (col === 'CONTROL') $('<th>').text("Control").appendTo(tr);
            if (col === 'HEARTBEAT') $('<th>').text("Heartbeat").appendTo(tr);
            if (col === 'LIFEEVENT') $('<th>').text("Life Event").appendTo(tr);
            if (col === 'PROCID') $('<th>').text("Proc ID").appendTo(tr);
            if (col === 'MESHID') $('<th>').text("Mesh ID").appendTo(tr);
            if (col === 'COMMAND') $('<th>').text("Command").appendTo(tr);
            if (col === 'HOST') $('<th>').text("Host").appendTo(tr);
        }
        tr.appendTo(this.table);
        const bg = window.getComputedStyle(tr.get()).getPropertyValue('background-color');
        tr.find('th').css({position: 'sticky', top:0, left:0, background: bg});

        for (const task of taskList) {
            let buttons = $('<span>');
            let startButton = $('<button>').text('Start').appendTo(buttons).css('margin-right', '0.5em');
            let stopButton = $('<button>').text('Stop').appendTo(buttons).css('margin-right', '0.5em');
            let killButton = $('<button>').text('Kill').appendTo(buttons).css('margin-right', '0.5em');
            let purgeButton = $('<button>').text('Purge').appendTo(buttons).css('margin-right', '0.5em');
            let status_label = task.status;
            if (task.status == 'inactive') {
                status_label = '&#x2615; inactive';                
            }
            else if (task.status == 'running') {
                status_label = '&#x1f3c3; running';
            }
            else if (task.status == 'crashed') {
                status_label = '<span style="color:#d81b60">&#x1f6a8; crashed</span>';
            }
            else if (task.status == 'ghost') {
                status_label = '<span style="color:#d81b60">&#x1f47b; ghost</span>';
            }
            startButton.enabled(['inactive', 'crashed'].includes(task.status));
            stopButton.enabled(task.status == 'running');
            killButton.enabled(task.proc_id != null && task.proc_id.length > 0);
            purgeButton.enabled(task.status == 'ghost');

            let command = $('<span>').text('...(mouse here)...');
            command.attr('title', task.command??'(none)');
            
            let tr = $('<tr>');
            if (
                this._isSecure && task.command && (
                    task.command.startsWith(`slowdash-task sd_contents/slowtask-`) ||
                    task.command.startsWith(`slowdash-task config/slowtask-`)
                )
            ){
                name = `<a href="slowedit.html?filename=slowtask-${task.name}.py" target="_blank">${task.name}</a>`;
                $('<td>').appendTo(tr).html(name);
            }
            else {
                $('<td>').appendTo(tr).text(task.name);
            }

            for (const col of this._columns) {
                if (col === 'STATUS') $('<td>').appendTo(tr).html(status_label);
                if (col === 'CONTROL') $('<td>').appendTo(tr).append(buttons);
                if (col === 'HEARTBEAT') $('<td>').appendTo(tr).text(task.heartbeat ?? '');
                if (col === 'LASTEVENT') $('<td>').appendTo(tr).text(task.last_event ?? '');
                if (col === 'PROCID') $('<td>').appendTo(tr).text((task.proc_id ?? []).join(','));
                if (col === 'MESHID') $('<td>').appendTo(tr).text(task.mesh_id ?? '');
                if (col === 'COMMAND') $('<td>').appendTo(tr).append(command);
                if (col === 'HOST') $('<td>').appendTo(tr).text(task.host ?? '');
            }
            
            tr.appendTo(this.table);

            tr.find('button').bind('click', e=>{
                tr.find('button').enabled(false);
                const action = $(e.target).text().toLowerCase();
                this._sendControl(task.name, action, e);
            });
        }
    }


    _handleStdout(data) {
        const now = new JGDateTime().asString('%b %d, %H:%M:%S');
        if (this._consoleLines.length > 100) {
            this._consoleLines.shift();
        }
        for (let line of data.text.split('\n')) {
            line = line.trimEnd();
            if (line.length > 0) {
                this._consoleLines.push(now + '  ' + (data.name + ': ').padEnd(20, ' ') + line);
            }
        }

        this.consoleDiv.text(this._consoleLines.join('\n'));
        this.consoleDiv.get().scrollTop = this.consoleDiv.get().scrollHeight;
    }
}




class LogPanel extends Panel {
    static describe() {
        return { type: 'log', label: '' };
    }

    
    static buildConstructRows(table, on_done=config=>{}) {
    }

    
    constructor(div, style={}) {
        super(div, style);

        this.frameDiv = $('<div>').appendTo(div);        
        this.titleDiv = $('<div>').appendTo(this.frameDiv);
        this.contentDiv = $('<div>').appendTo(this.frameDiv);
        this.alarmDiv = $('<div>').appendTo(this.contentDiv);        
        this.logDiv = $('<div>').appendTo(this.contentDiv);
        
        this.alarmDiv.html('<span style="filter:opacity(70%)grayscale(100%)">&#x1f6a8; </span><span style="color:gray">No Errors</span>');
        this.logDiv.html('<tr><td></td></tr><tr><td>loading log messages...</td></tr>');

        this._logLines = [];
        this._initialLogsLoaded = false;
        
        this.frameDiv.css({
            width:'calc(100% - 44px)',
            height:'calc(100% - 44px)',
            margin: '10px 10px 10px 10px',
            padding:'10px',
            overflow:'auto',
        });
        this.titleDiv.css({
            width:'calc(100% - 10px)',
            'font-family': 'sans-serif',
            'font-size': '20px',
            'font-weight': 'normal',
            'margin': '0',
            'margin-bottom': '10px',
            'white-space': 'nowrap',
            'overflow': 'hidden',
        });
        this.contentDiv.css({
            position: 'relative',
            width:'100%',
            height:'calc(100% - 10px - 30px)',
            margin: 0,
            padding:0,
            overflow:'hidden',
        });
        this.alarmDiv.css({
            position: 'relative',
            width:'100%',
            height:'2em',
            margin: 0,
            padding:0,
            overflow:'hidden',
        });
        this.logDiv.css({
            position: 'relative',
            width:'calc(100% - 14px)',
            height:'calc(100% - 14px - 2em)',
            margin: 0,
            padding: '5px',
            overflow:'auto',
            'white-space': 'pre',
            'font-family': 'monospace',
            'font-size': '100%',
        });
        
        this.titleDiv.html('Log Messages');
    }

    
    configure(config, options={}, callbacks={}) {
        super.configure(config, options, callbacks);

        this.config.max_lines = this.config.max_lines ?? 100;
        
        this._logLines = [];
        this._initialLogsLoaded = false;
    }


    fillDataRequest(dataRequest) {
        dataRequest.append('@mesh:sd.log.>');
    }

    
    draw(dataPacket, displayTimeRange=null) {
        if (! this.initialLogsLoaded) {
            this._load();
            this.initialLogsLoaded = true;
        }
        
        if (! dataPacket.__meta.isStreaming) {
            return;
        }
        if ('@mesh:sd.log.>' in dataPacket) {
            const log = dataPacket['@mesh:sd.log.>'];
            this._render([
                [ log.timestamp, log.level_name, log.logger, log.module, log.message ]
            ]);
        }
    }

    
    async _load() {
        let logs = [];
        try {
            const response = await fetch('api/log');
            logs = await response.json();
        }
        catch (e) {
            console.log("Error on fetching task status: ", e);
        }
        
        this._render(logs.table);
    }

    
    _render(logs) {
        for (const [ts, level, logger, location, message] of logs) {
            const time = new JGDateTime(ts).asString('%b %d, %H:%M:%S');
            const source = logger + ' (' + location + ')';
            let line = time + '  ' + level.padEnd(10, ' ') + (source + ': ').padEnd(25, ' ') + message;
            
            let color = null;
            if (level.startsWith('ERR')) {
                color = 'red';
            }
            else if (level.startsWith('WARN')) {
                color = 'blue';
            }
            else if (level.startsWith('DEB')) {
                color = 'grey';
            }
            if (color != null) {
                line = `<span style="color:${color}">${line}</span>`;
            }
            
            this._logLines.push(line);
            
            if (this._logLines.length > this.config.max_lines) {
                this._logLines.shift();
            }

            if (level.startsWith('ERR')) {
                this.alarmDiv.html(`&#x1f6a8; <span style="color:red">${message}</span>`);
            }
        }

        this.logDiv.html(this._logLines.join('\n'));
        this.logDiv.get().scrollTop = this.logDiv.get().scrollHeight;
    }
}
