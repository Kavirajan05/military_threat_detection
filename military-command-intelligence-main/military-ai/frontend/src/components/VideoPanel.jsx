import React, { useRef, useEffect, useState } from 'react';
import { Upload, Video, RefreshCw, Play } from 'lucide-react';

const VideoPanel = () => {
    const videoRef = useRef(null);
    const imgRef = useRef(null);
    const [selectedFile, setSelectedFile] = useState(null);
    const [uploading, setUploading] = useState(false);
    const [currentMode, setCurrentMode] = useState('simulator');
    const [uploadStatus, setUploadStatus] = useState('');
    const [isDragging, setIsDragging] = useState(false);
    const [isAnalyzing, setIsAnalyzing] = useState(false);

    useEffect(() => {
        // Check current mode on mount
        fetch('http://localhost:8000/current_mode')
            .then(res => res.json())
            .then(data => {
                setCurrentMode(data.mode);
                if (data.mode === 'video') {
                    setIsAnalyzing(true);
                }
            })
            .catch(err => console.error('Error fetching mode:', err));
    }, []);

    const handleFileSelect = (file) => {
        if (file && file.type.startsWith('video/')) {
            setSelectedFile(file);
            setUploadStatus('');
        } else {
            setUploadStatus('Please select a valid video file');
        }
    };

    const handleDrop = (e) => {
        e.preventDefault();
        setIsDragging(false);
        const file = e.dataTransfer.files[0];
        handleFileSelect(file);
    };

    const handleDragOver = (e) => {
        e.preventDefault();
        setIsDragging(true);
    };

    const handleDragLeave = () => {
        setIsDragging(false);
    };

    const handleUpload = async () => {
        if (!selectedFile) {
            setUploadStatus('Please select a file first');
            return;
        }

        setUploading(true);
        setUploadStatus('Uploading and processing video...');

        const formData = new FormData();
        formData.append('file', selectedFile);

        try {
            console.log('Uploading video:', selectedFile.name);
            const response = await fetch('http://localhost:8000/upload_video', {
                method: 'POST',
                body: formData,
            });

            const data = await response.json();
            console.log('Upload response:', data);

            if (data.status === 'success') {
                setUploadStatus(`✓ Analysis started: ${selectedFile.name}`);
                setCurrentMode('video');
                setIsAnalyzing(true);
                // Clear the file after 2 seconds to show video
                setTimeout(() => {
                    setUploadStatus('');
                }, 2000);
            } else {
                setUploadStatus(`✗ Upload failed: ${data.message}`);
            }
        } catch (error) {
            console.error('Upload error:', error);
            setUploadStatus(`✗ Error: ${error.message}`);
        } finally {
            setUploading(false);
        }
    };

    const switchMode = async (mode) => {
        try {
            const response = await fetch(`http://localhost:8000/switch_mode/${mode}`, {
                method: 'POST',
            });

            const data = await response.json();

            if (data.status === 'success') {
                setCurrentMode(mode);
                setUploadStatus(`Switched to ${mode} mode`);
                if (mode === 'video') {
                    setIsAnalyzing(true);
                } else {
                    setIsAnalyzing(false);
                }
            } else {
                setUploadStatus(`✗ ${data.message}`);
            }
        } catch (error) {
            setUploadStatus(`✗ Error: ${error.message}`);
        }
    };

    return (
        <div className="h-full w-full bg-military-900 rounded-lg overflow-hidden border border-military-700 relative">
            {/* Mode Indicator */}
            <div className="absolute top-2 left-2 z-20 flex items-center space-x-2">
                <div className={`text-white text-xs px-2 py-1 rounded flex items-center space-x-1 ${
                    currentMode === 'video' ? 'bg-accent-600 animate-pulse' : 'bg-military-700'
                }`}>
                    <Video size={12} />
                    <span>{currentMode === 'video' ? 'VIDEO ANALYSIS' : 'UPLOAD MODE'}</span>
                </div>
            </div>

            <div className="absolute top-2 right-2 text-white text-xs bg-black/50 px-2 py-1 rounded z-10">
                Video Intelligence
            </div>

            {/* Video Stream - Show when analyzing */}
            {isAnalyzing && currentMode === 'video' && (
                <div className="w-full h-full">
                    <img 
                        ref={imgRef}
                        src="http://localhost:8000/video_feed"
                        alt="Video Analysis"
                        className="w-full h-full object-contain"
                        style={{ imageRendering: 'auto' }}
                    />
                    <div className="absolute bottom-2 left-2 bg-red-600 text-white text-xs px-2 py-1 rounded flex items-center animate-pulse">
                        <div className="w-2 h-2 bg-white rounded-full mr-2"></div>
                        LIVE ANALYSIS
                    </div>
                </div>
            )}

            {/* Main Content Area - Show when not analyzing */}
            {!isAnalyzing && (
                <div className="w-full h-full flex flex-col items-center justify-center p-4">
                {!selectedFile && !uploading && (
                    <div
                        onDrop={handleDrop}
                        onDragOver={handleDragOver}
                        onDragLeave={handleDragLeave}
                        className={`w-full h-full border-2 border-dashed rounded-lg flex flex-col items-center justify-center transition-colors ${
                            isDragging 
                                ? 'border-accent-500 bg-accent-900/20' 
                                : 'border-military-600 bg-military-800/50'
                        }`}
                    >
                        <Upload size={48} className="text-military-500 mb-4" />
                        <p className="text-military-400 text-sm mb-2">Drag & drop video file here</p>
                        <p className="text-military-500 text-xs mb-4">or</p>
                        <label className="px-4 py-2 bg-accent-600 hover:bg-accent-700 text-white text-sm font-semibold rounded cursor-pointer transition-colors">
                            <input
                                type="file"
                                accept="video/*"
                                onChange={(e) => handleFileSelect(e.target.files[0])}
                                className="hidden"
                            />
                            Choose Video File
                        </label>
                        <p className="text-military-500 text-xs mt-4">Supported: MP4, AVI, MOV, MKV</p>
                    </div>
                )}

                {selectedFile && !uploading && (
                    <div className="w-full h-full flex flex-col items-center justify-center space-y-4">
                        <div className="text-center">
                            <Video size={64} className="text-accent-500 mb-4 mx-auto" />
                            <p className="text-white text-sm font-semibold mb-2">Selected File:</p>
                            <p className="text-accent-400 text-xs mb-1">{selectedFile.name}</p>
                            <p className="text-military-500 text-xs">
                                {(selectedFile.size / 1024 / 1024).toFixed(2)} MB
                            </p>
                        </div>

                        <div className="flex space-x-3">
                            <button
                                onClick={handleUpload}
                                className="px-6 py-3 bg-accent-600 hover:bg-accent-700 text-white text-sm font-semibold rounded transition-colors flex items-center"
                            >
                                <Play size={16} className="mr-2" />
                                Start Analysis
                            </button>
                            <button
                                onClick={() => setSelectedFile(null)}
                                className="px-6 py-3 bg-military-700 hover:bg-military-600 text-white text-sm font-semibold rounded transition-colors"
                            >
                                Cancel
                            </button>
                        </div>
                    </div>
                )}

                {uploading && (
                    <div className="flex flex-col items-center justify-center space-y-4">
                        <RefreshCw size={48} className="text-accent-500 animate-spin" />
                        <p className="text-white text-sm">{uploadStatus}</p>
                        <div className="w-64 h-2 bg-military-700 rounded-full overflow-hidden">
                            <div className="h-full bg-accent-500 animate-pulse"></div>
                        </div>
                    </div>
                )}

                {uploadStatus && !uploading && (
                    <div className={`absolute bottom-4 left-4 right-4 text-xs p-3 rounded ${
                        uploadStatus.startsWith('✓') 
                            ? 'bg-green-900/50 text-green-400 border border-green-700' 
                            : uploadStatus.startsWith('✗')
                            ? 'bg-red-900/50 text-red-400 border border-red-700'
                            : 'bg-blue-900/50 text-blue-400 border border-blue-700'
                    }`}>
                        {uploadStatus}
                    </div>
                )}
                </div>
            )}

            {/* Mode Toggle at Bottom */}
            {selectedFile && (
                <div className="absolute bottom-4 left-1/2 transform -translate-x-1/2 flex space-x-2 bg-military-800 p-2 rounded-lg border border-military-700">
                    <button
                        onClick={() => switchMode('simulator')}
                        className={`px-4 py-1.5 text-xs font-semibold rounded transition-colors ${
                            currentMode === 'simulator'
                                ? 'bg-green-600 text-white'
                                : 'bg-military-700 text-military-400 hover:bg-military-600'
                        }`}
                    >
                        SIMULATOR
                    </button>
                    <button
                        onClick={() => switchMode('video')}
                        className={`px-4 py-1.5 text-xs font-semibold rounded transition-colors ${
                            currentMode === 'video'
                                ? 'bg-accent-600 text-white'
                                : 'bg-military-700 text-military-400 hover:bg-military-600'
                        }`}
                    >
                        VIDEO
                    </button>
                </div>
            )}
        </div>
    );
};

export default VideoPanel;
