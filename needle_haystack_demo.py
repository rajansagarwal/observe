#!/usr/bin/env python3
"""
Needle in Haystack Demo - Lots of logs with a critical error buried inside
"""

import time
import random

def generate_normal_logs():
    """Generate realistic application logs"""
    
    services = ["auth-service", "user-service", "payment-service", "notification-service", "analytics-service"]
    log_levels = ["INFO", "DEBUG", "WARN"]
    
    normal_messages = [
        "Processing user request",
        "Database connection established", 
        "Cache hit for key",
        "API rate limit check passed",
        "Session validated successfully",
        "Metrics collected and sent",
        "Health check completed",
        "Background job scheduled",
        "Configuration loaded",
        "Memory usage: {}MB",
        "Response time: {}ms",
        "Queue size: {} items",
        "Active connections: {}",
        "Processed {} events",
        "User {} logged in",
        "Order {} created",
        "Payment {} processed",
        "Email {} sent",
        "Report {} generated",
        "Backup {} completed"
    ]
    
    for i in range(150):  # Generate lots of normal logs
        service = random.choice(services)
        level = random.choice(log_levels)
        message = random.choice(normal_messages)
        
        # Add some realistic values
        if "{}" in message:
            if "MB" in message:
                message = message.format(random.randint(100, 2000))
            elif "ms" in message:
                message = message.format(random.randint(50, 500))
            elif "items" in message:
                message = message.format(random.randint(0, 100))
            elif "connections" in message:
                message = message.format(random.randint(10, 200))
            elif "events" in message:
                message = message.format(random.randint(100, 1000))
            else:
                message = message.format(f"usr_{random.randint(1000, 9999)}")
        
        timestamp = f"2024-01-15 10:{30 + i//3:02d}:{i%60:02d}"
        print(f"{timestamp} [{level}] {service}: {message}")
        
        # Insert the critical error at a random point in the middle
        if i == 15:  # Needle in the haystack
            print(f"2024-01-15 10:32:15 [ERROR] payment-service: Database connection pool exhausted - max_connections=50, current=50, waiting=127")
            print(f"2024-01-15 10:32:15 [ERROR] payment-service: Failed to acquire database connection after 30s timeout")
            print(f"2024-01-15 10:32:15 [CRITICAL] payment-service: Payment processing halted - unable to connect to primary database")
            print(f"2024-01-15 10:32:16 [ERROR] payment-service: 23 payment transactions failed in last 30 seconds")
            print(f"2024-01-15 10:32:16 [WARN] payment-service: Falling back to read-only replica")
            print(f"2024-01-15 10:32:16 [ERROR] payment-service: Read replica also unavailable - connection refused")
            print(f"2024-01-15 10:32:17 [CRITICAL] payment-service: ALL DATABASE CONNECTIONS FAILED - PAYMENT SYSTEM DOWN")
        
        # Add a few more critical issues scattered throughout
        elif i == 120:
            print(f"2024-01-15 10:34:00 [ERROR] auth-service: Redis cluster node redis-node-3 unreachable")
            print(f"2024-01-15 10:34:01 [WARN] auth-service: Session store degraded - 2/3 nodes available")
            
        elif i == 140:
            print(f"2024-01-15 10:34:20 [ERROR] user-service: OutOfMemoryError: Java heap space")
            print(f"2024-01-15 10:34:20 [CRITICAL] user-service: Service crashed - attempting restart")
        
        # Simulate real-time logging
        if i % 10 == 0:
            time.sleep(0.2)  # Slower for dramatic effect
        else:
            time.sleep(0.05)  # Fast normal logs
            
    print("\n" + "="*80)
    print("📊 LOG SUMMARY:")
    print("  Total entries: 156")
    print("  Normal operations: 153")
    print("  Critical issues found: 3")
    print("  - Payment system database failure (CRITICAL)")
    print("  - Auth service Redis degradation (WARNING)")  
    print("  - User service memory crash (CRITICAL)")
    print("="*80)

def simulate_system_monitoring():
    """Simulate a system monitoring scenario"""
    print("🔍 SYSTEM MONITORING - Production Environment")
    print("Monitoring 5 microservices across 3 availability zones")
    print("Log aggregation started at 2024-01-15 10:30:00")
    print("-" * 80)
    
    generate_normal_logs()

if __name__ == "__main__":
    simulate_system_monitoring()