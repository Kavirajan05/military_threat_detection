import React from 'react';
import { Activity, AlertTriangle, MapPin, Users, Video } from 'lucide-react';

const Card = ({ title, value, icon: Icon, color }) => (
    <div className={`bg-military-800 p-4 rounded-lg shadow-lg border-l-4 ${color}`}>
        <div className="flex items-center justify-between">
            <div>
                <p className="text-military-400 text-sm uppercase tracking-wider">{title}</p>
                <h3 className="text-2xl font-bold text-white mt-1">{value}</h3>
            </div>
            <div className={`p-3 rounded-full bg-military-700 ${color.replace('border-', 'text-')}`}>
                <Icon size={24} />
            </div>
        </div>
    </div>
);

const OverviewCards = ({ units = {}, alerts = [] }) => {
    const activeUnitsCount = Object.keys(units).length;
    const threatAlertsCount = alerts.length;
    const highRiskZonesCount = 1;
    const coordinationEventsCount = alerts.filter(a => a.type === 'Convergence').length;

    const stats = [
        { title: 'Active Units', value: activeUnitsCount, icon: Users, color: 'border-blue-500' },
        { title: 'Threat Alerts', value: threatAlertsCount, icon: AlertTriangle, color: 'border-red-500' },
        { title: 'High Risk Zones', value: highRiskZonesCount, icon: MapPin, color: 'border-orange-500' },
        { title: 'Coordination Events', value: coordinationEventsCount, icon: Activity, color: 'border-purple-500' },
        { title: 'Video Feeds', value: '1', icon: Video, color: 'border-green-500' },
    ];

    return (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4 mb-6">
            {stats.map((stat, index) => (
                <Card key={index} {...stat} />
            ))}
        </div>
    );
};

export default OverviewCards;
