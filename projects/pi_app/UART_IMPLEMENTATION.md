# UART-Triggered Cart Operations Implementation

This implementation provides a complete UART-triggered cart operations system with strict payload validation, camera barcode scanning, manual quantity input, transactional error handling, and a simulation system for development.

## Architecture Overview

### 1. UART Abstraction Layer

- **BaseUart**: Abstract base class defining the UART interface
- **RealUart**: Implementation for real hardware using pyserial
- **MockUart**: Development implementation for testing and simulation
- **UartFactory**: Factory class for creating appropriate UART instances based on configuration

### 2. Transaction Pipeline

The system follows a strict transaction pipeline:

1. **UART Event Reception** → Pydantic validation
2. **Barcode Acquisition** → Camera scan or manual entry
3. **Quantity Input** → User confirmation with validation
4. **Cart Operation** → Backend API call with error handling
5. **UI Update** → Navigate to cart screen with updated state

### 3. Components

#### Backend (FastAPI)
- **CartOpRequest/CartOpResponse**: Pydantic models for API communication
- **POST /api/cart/op**: Transactional cart operation endpoint
- Validates product existence, stock availability, and user permissions
- Atomic database operations with proper error handling

#### Qt Client
- **UARTListener**: Thread-based UART communication
- **EventController**: Central coordinator for transaction pipeline
- **MockUARTQObject**: Qt-compatible mock UART for simulation
- **QuantityDialog**: User input for quantity with validation
- **CameraScanScreen**: Barcode scanning with manual fallback
- **ToastWidget**: Non-blocking notifications

### 4. Configuration Modes

#### Development Mode (`MODE=dev`)
- Uses MockUart for UART simulation
- Shows "Simulate UART Event" button on home screen
- Provides menu for testing different event types
- All events go through same pipeline as real UART

#### Production Mode (`MODE=prod`)
- Uses RealUart with actual serial hardware
- No simulation UI elements
- Connects to configured serial port

## Key Features

### 1. Strict Payload Validation
- Pydantic models ensure data integrity
- Invalid events are ignored with user notification
- Validation happens before any UI changes

### 2. Non-Blocking UI
- All UART operations run in background threads
- API calls use worker threads
- Progress indicators for long operations
- User can cancel at any step

### 3. Transactional Safety
- Database operations are atomic
- Failures roll back completely
- No partial cart updates
- Clear error messages to user

### 4. Error Handling
- Validation errors: Non-blocking toast notifications
- Operation errors: Modal dialogs with context
- Network errors: Retry suggestions
- Hardware errors: Graceful degradation

### 5. Event Flow Control
- Debouncing prevents duplicate events
- Transaction locking prevents concurrent operations
- State management ensures proper flow
- Cancellation support at each step

## Usage Examples

### Simulating Events (Development)
```python
# In dev mode, use the simulation button or:
mock_uart.emit_valid_add("1234567890123", 2)  # Add with barcode
mock_uart.emit_add_with_scan_required(1)      # Add requiring scan
mock_uart.emit_valid_remove("1234567890123", 1)  # Remove with barcode
mock_uart.emit_invalid()                      # Test error handling
```

### UART Event Format
```json
{
  "action": "add",           // "add" or "remove"
  "barcode": "1234567890123", // Optional - triggers scan if missing
  "quantity": 2,             // Required, must be > 0
  "source": "uart",          // "uart" or "ui"
  "ts": "2024-01-01T12:00:00Z" // Optional timestamp
}
```

### API Request/Response
```python
# Request
{
  "action": "add",
  "barcode": "1234567890123",
  "quantity": 2
}

# Response
{
  "success": true,
  "message": "Cart updated: add 2x Product Name",
  "cart_total_items": 5
}
```

## Testing

### Manual Testing
1. Run `python test_uart_system.py` in the qt_client directory
2. Click "Simulate UART Event" button in dev mode
3. Test various scenarios:
   - Valid add/remove with barcode
   - Events requiring scanning
   - Invalid payloads
   - Network errors
   - User cancellations

### Automated Testing
- Unit tests for each component
- Integration tests for full pipeline
- Mock backend for isolated testing
- Error injection for resilience testing

## Configuration

### Environment Variables
- `MODE`: "dev" or "prod" 
- `SERIAL_PORT`: Hardware serial port (e.g., "/dev/ttyACM0")
- `SERIAL_BAUDRATE`: Baud rate (default: 115200)
- `API_BASE_URL`: Backend API URL

### Settings File
```python
# config/settings.py
class Settings(BaseSettings):
    MODE: str = "dev"
    SERIAL_PORT: str = "/dev/ttyACM0"
    SERIAL_BAUDRATE: int = 115200
    API_BASE_URL: str = "http://127.0.0.1:5001"
```

## File Structure

```
qt_client/
├── utils/
│   ├── base_uart.py          # Abstract UART interface
│   ├── real_uart.py          # Hardware UART implementation
│   ├── mock_uart.py          # Development UART implementation
│   ├── uart_factory.py      # UART factory
│   ├── uart_listener.py     # Thread-based UART listener
│   └── event_controller.py  # Transaction pipeline coordinator
├── screens/
│   ├── camera_scan_screen.py # Barcode scanning UI
│   └── quantity_dialog.py   # Quantity input UI
├── widgets/
│   └── toast_widget.py      # Non-blocking notifications
└── main.py                  # Application integration

backend/
├── models.py                # Pydantic models
├── cart/
│   └── routes.py           # Cart operation endpoints
└── main.py                 # FastAPI application
```

## Performance Considerations

- UART reading is non-blocking with configurable timeouts
- Database operations use connection pooling
- UI updates are batched to prevent flicker
- Memory usage is optimized for embedded systems
- Network requests have retry logic with exponential backoff

## Security

- All API requests require authentication
- Input validation prevents injection attacks
- UART data is sanitized before processing
- Error messages don't expose internal details
- Database operations use parameterized queries
