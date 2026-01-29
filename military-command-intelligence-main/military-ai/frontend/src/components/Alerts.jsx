import React from 'react';
import { AlertTriangle, CheckCircle, Clock } from 'lucide-react';

const AlertItem = ({ alert, onInvestigate, onDismiss }) => {
    const { level, message, time, type, lstm_probs } = alert;
    const color = level === 'HIGH' || level === 'CRITICAL' ? 'bg-accent-600' : level === 'MEDIUM' ? 'bg-accent-500' : 'bg-military-500';
    return (
        <div className="flex items-start space-x-3 p-3 bg-military-800 rounded-lg mb-2 border border-military-700 animate-fade-in">
            <div className={`p-2 rounded-full ${color} text-white`}>
                <AlertTriangle size={16} />
            </div>
            <div className="flex-1">
                <div className="flex justify-between items-center">
                    <h4 className="font-bold text-white text-sm">{type}</h4>
                    <span className="text-xs text-military-400 flex items-center"><Clock size={10} className="mr-1" /> {time}</span>
                </div>
                <p className="text-sm text-military-300 mt-1">{message}</p>
                
                {/* Show LSTM probabilities if available */}
                {lstm_probs && (
                    <div className="mt-2 bg-military-900 p-2 rounded text-xs">
                        <div className="font-semibold text-military-300 mb-1">AI Analysis:</div>
                        <div className="space-y-1">
                            <div className="flex justify-between">
                                <span className="text-green-400">Normal:</span>
                                <span className="text-white">{(lstm_probs.normal * 100).toFixed(1)}%</span>
                            </div>
                            <div className="flex justify-between">
                                <span className="text-yellow-400">Suspicious:</span>
                                <span className="text-white">{(lstm_probs.suspicious * 100).toFixed(1)}%</span>
                            </div>
                            <div className="flex justify-between">
                                <span className="text-red-400">Hostile:</span>
                                <span className="text-white">{(lstm_probs.hostile * 100).toFixed(1)}%</span>
                            </div>
                        </div>
                    </div>
                )}
                
                <div className="mt-2 flex space-x-2">
                    <button onClick={() => onInvestigate(alert)} className="text-xs bg-military-700 hover:bg-military-600 px-2 py-1 rounded text-white transition-colors">Investigate</button>
                    <button onClick={() => onDismiss(alert)} className="text-xs bg-military-700 hover:bg-military-600 px-2 py-1 rounded text-white transition-colors">Dismiss</button>
                </div>
            </div>
        </div>
    );
};

const Alerts = ({ alerts = [], onInvestigate, onDismiss }) => {
    return (
        <div className="h-full flex flex-col bg-military-900 rounded-lg border border-military-700 overflow-hidden">
            <div className="p-3 bg-military-800 border-b border-military-700 flex justify-between items-center flex-shrink-0">
                <h3 className="font-bold text-white">Active Alerts</h3>
                <span className="bg-accent-600 text-white text-xs px-2 py-0.5 rounded-full">{alerts.length} New</span>
            </div>
            <div className="flex-1 overflow-y-auto p-3 custom-scrollbar min-h-0">
                {alerts.map((alert, index) => (
                    <AlertItem key={alert.id || index} alert={alert} onInvestigate={onInvestigate} onDismiss={onDismiss} />
                ))}
                {alerts.length === 0 && (
                    <div className="text-center text-military-500 mt-10 text-sm">No active threats detected.</div>
                )}
            </div>
            <div className="p-3 bg-military-800 border-t border-military-700 flex-shrink-0">
                <h3 className="font-bold text-white mb-2">Commander Tasks</h3>
                <div className="space-y-2">
                    <div className="flex items-center text-sm text-military-300">
                        <CheckCircle size={14} className="mr-2 text-green-500" /> Review Sector 4 Footage
                    </div>
                    <div className="flex items-center text-sm text-military-300">
                        <CheckCircle size={14} className="mr-2 text-military-500" /> Authorize Drone Deploy
                    </div>
                </div>
            </div>
        </div>
    );
};

export default Alerts;
