// Main JavaScript file for YOLO Vision Sentinel

document.addEventListener('DOMContentLoaded', function() {
    // Initialize Feather icons
    feather.replace();
    
    // Mobile menu toggle
    const mobileMenuButton = document.getElementById('mobile-menu-button');
    const mobileMenu = document.getElementById('mobile-menu');
    
    if (mobileMenuButton && mobileMenu) {
        mobileMenuButton.addEventListener('click', function() {
            const expanded = this.getAttribute('aria-expanded') === 'true';
            this.setAttribute('aria-expanded', !expanded);
            mobileMenu.classList.toggle('hidden');
        });
    }
    
    // Initialize all modals
    initializeModals();
    
    // Initialize form handlers
    initializeForms();
    
    // Initialize real-time updates
    initializeRealTimeUpdates();
});

// Modal functionality
function initializeModals() {
    // Add camera modal
    const addCameraButtons = document.querySelectorAll('[data-add-camera]');
    const addCameraModal = document.getElementById('add-camera-modal');
    
    addCameraButtons.forEach(button => {
        button.addEventListener('click', function() {
            if (addCameraModal) {
                addCameraModal.classList.remove('hidden');
            }
        });
    });
    
    // Close modal buttons
    const closeModalButtons = document.querySelectorAll('[data-close-modal]');
    closeModalButtons.forEach(button => {
        button.addEventListener('click', function() {
            const modal = this.closest('.fixed.inset-0.z-50');
            if (modal) {
                modal.classList.add('hidden');
            }
        });
    });
    
    // Close modal on backdrop click
    const modals = document.querySelectorAll('.fixed.inset-0.z-50');
    modals.forEach(modal => {
        modal.addEventListener('click', function(e) {
            if (e.target === this) {
                this.classList.add('hidden');
            }
        });
    });
}

// Form handling
function initializeForms() {
    // Add camera form
    const addCameraForm = document.getElementById('add-camera-form');
    if (addCameraForm) {
        // Удаляем существующие обработчики, чтобы избежать дублирования
        addCameraForm.removeEventListener('submit', handleAddCamera);
        addCameraForm.addEventListener('submit', function(e) {
            e.preventDefault();
            handleAddCamera(this);
        });
    }
    
    // Search functionality
    const searchInputs = document.querySelectorAll('input[placeholder*="Search"]');
    searchInputs.forEach(input => {
        input.addEventListener('input', function() {
            handleSearch(this.value, this.dataset.target);
        });
    });
    
    // Filter functionality
    const filterSelects = document.querySelectorAll('select[data-filter]');
    filterSelects.forEach(select => {
        select.addEventListener('change', function() {
            handleFilter(this.value, this.dataset.target);
        });
    });
}

// Add camera handler
async function handleAddCamera(form) {
    const formData = new FormData(form);
    const data = {
        name: formData.get('name'),
        description: formData.get('description'),
        stream_url: formData.get('stream_url'),
        active: formData.get('active') === 'on'
    };
    
    // Валидация
    if (!data.name.trim()) {
        showNotification('Пожалуйста, введите название камеры', 'error');
        return;
    }
    
    try {
        const response = await fetch('/api/cameras', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(data)
        });
        
        const result = await response.json();
        
        if (response.ok && result.success) {
            showNotification('Камера успешно добавлена!', 'success');
            form.reset();
            // Закрываем модальное окно
            const modal = document.getElementById('add-camera-modal');
            if (modal) {
                modal.classList.add('hidden');
            }
            // Обновляем страницу для отображения новой камеры
            location.reload();
        } else {
            throw new Error(result.error || 'Failed to add camera');
        }
    } catch (error) {
        console.error('Error adding camera:', error);
        showNotification('Ошибка при добавлении камеры: ' + error.message, 'error');
    }
}

// Search functionality
function handleSearch(query, target) {
    const elements = document.querySelectorAll(`[data-searchable="${target}"]`);
    elements.forEach(element => {
        const text = element.textContent.toLowerCase();
        const matches = text.includes(query.toLowerCase());
        element.style.display = matches ? '' : 'none';
    });
}

// Filter functionality
function handleFilter(value, target) {
    const elements = document.querySelectorAll(`[data-filterable="${target}"]`);
    elements.forEach(element => {
        const elementValue = element.dataset.filterValue;
        const matches = value === 'all' || elementValue === value;
        element.style.display = matches ? '' : 'none';
    });
}

// Real-time updates
function initializeRealTimeUpdates() {
    // Update stats every 30 seconds
    setInterval(updateStats, 30000);
    
    // Update camera status every 10 seconds
    setInterval(updateCameraStatus, 10000);
}

// Update dashboard stats
async function updateStats() {
    try {
        const response = await fetch('/api/stats');
        if (response.ok) {
            const stats = await response.json();
            updateStatsDisplay(stats);
        }
    } catch (error) {
        console.error('Error updating stats:', error);
    }
}

// Update stats display
function updateStatsDisplay(stats) {
    const activeCamerasElement = document.querySelector('[data-stat="active-cameras"]');
    const detectionsTodayElement = document.querySelector('[data-stat="detections-today"]');
    const peopleTodayElement = document.querySelector('[data-stat="people-today"]');
    const vehiclesTodayElement = document.querySelector('[data-stat="vehicles-today"]');
    const alertsTodayElement = document.querySelector('[data-stat="alerts-today"]');
    const videoExportsElement = document.querySelector('[data-stat="video-exports"]');
    
    if (activeCamerasElement) activeCamerasElement.textContent = stats.active_cameras;
    if (detectionsTodayElement) detectionsTodayElement.textContent = stats.detections_today;
    if (peopleTodayElement) peopleTodayElement.textContent = stats.people_count_today || 0;
    if (vehiclesTodayElement) vehiclesTodayElement.textContent = stats.vehicles_count_today || 0;
    if (alertsTodayElement) alertsTodayElement.textContent = stats.alerts_today;
    if (videoExportsElement) videoExportsElement.textContent = stats.video_exports;
}

// Update camera status
async function updateCameraStatus() {
    try {
        const response = await fetch('/api/cameras');
        if (response.ok) {
            const cameras = await response.json();
            updateCameraStatusDisplay(cameras);
        }
    } catch (error) {
        console.error('Error updating camera status:', error);
    }
}

// Update camera status display
function updateCameraStatusDisplay(cameras) {
    cameras.forEach(camera => {
        const statusElement = document.querySelector(`[data-camera-id="${camera.id}"] .status-indicator`);
        if (statusElement) {
            statusElement.className = `status-indicator ${getStatusClass(camera.status)}`;
            statusElement.textContent = camera.status.toUpperCase();
        }
    });
}

// Get status CSS class
function getStatusClass(status) {
    switch (status) {
        case 'active':
            return 'status-active';
        case 'inactive':
            return 'status-inactive';
        case 'offline':
            return 'status-offline';
        default:
            return 'status-inactive';
    }
}

// Notification system
function showNotification(message, type = 'info') {
    // Удаляем существующие уведомления того же типа
    const existingNotifications = document.querySelectorAll('.notification-item');
    existingNotifications.forEach(notification => {
        if (notification.dataset.type === type) {
            notification.remove();
        }
    });
    
    const notification = document.createElement('div');
    notification.className = `fixed top-4 right-4 p-4 rounded-lg shadow-lg z-50 notification-item ${getNotificationClass(type)}`;
    notification.dataset.type = type;
    notification.innerHTML = `
        <div class="flex items-center">
            <i data-feather="${getNotificationIcon(type)}" class="w-5 h-5 mr-2"></i>
            <span>${message}</span>
            <button class="ml-4 text-gray-500 hover:text-gray-700" onclick="this.parentElement.parentElement.remove()">
                <i data-feather="x" class="w-4 h-4"></i>
            </button>
        </div>
    `;
    
    document.body.appendChild(notification);
    feather.replace();
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        if (notification.parentElement) {
            notification.remove();
        }
    }, 5000);
}

// Get notification CSS class
function getNotificationClass(type) {
    switch (type) {
        case 'success':
            return 'bg-green-100 text-green-800 border border-green-200';
        case 'error':
            return 'bg-red-100 text-red-800 border border-red-200';
        case 'warning':
            return 'bg-yellow-100 text-yellow-800 border border-yellow-200';
        default:
            return 'bg-blue-100 text-blue-800 border border-blue-200';
    }
}

// Get notification icon
function getNotificationIcon(type) {
    switch (type) {
        case 'success':
            return 'check-circle';
        case 'error':
            return 'alert-circle';
        case 'warning':
            return 'alert-triangle';
        default:
            return 'info';
    }
}

// Utility functions
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

function formatTimeAgo(dateString) {
    const date = new Date(dateString);
    const now = new Date();
    const diffInSeconds = Math.floor((now - date) / 1000);
    
    if (diffInSeconds < 60) {
        return 'Just now';
    } else if (diffInSeconds < 3600) {
        const minutes = Math.floor(diffInSeconds / 60);
        return `${minutes} minute${minutes > 1 ? 's' : ''} ago`;
    } else if (diffInSeconds < 86400) {
        const hours = Math.floor(diffInSeconds / 3600);
        return `${hours} hour${hours > 1 ? 's' : ''} ago`;
    } else {
        const days = Math.floor(diffInSeconds / 86400);
        return `${days} day${days > 1 ? 's' : ''} ago`;
    }
}

// Export functions for global use
window.showNotification = showNotification;
window.formatDate = formatDate;
window.formatTimeAgo = formatTimeAgo;

