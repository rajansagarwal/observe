#!/usr/bin/env python3
"""
Realistic Production Logs Demo - Hundreds of normal logs with critical issues hidden
"""

import time
import random

def generate_microservices_logs():
    """Generate realistic microservices logs with subtle critical issues"""
    
    services = [
        "api-gateway", "auth-service", "user-service", "payment-service", 
        "inventory-service", "notification-service", "analytics-service",
        "cart-service", "order-service", "shipping-service", "review-service"
    ]
    
    operations = [
        "user login", "product search", "cart update", "payment process",
        "order created", "inventory check", "shipping calc", "review submit",
        "analytics track", "notification sent", "session validate", "cache refresh"
    ]
    
    normal_templates = [
        "Processing {operation} for user {user_id}",
        "Database query executed in {time}ms",
        "Cache hit for key {key}",
        "API call to {service} completed", 
        "Session {session_id} validated",
        "Rate limit check passed for {user_id}",
        "Health check completed - {status}",
        "Background job {job_id} scheduled",
        "Message published to queue {queue}",
        "Configuration reloaded",
        "Metrics batch sent - {count} events",
        "Connection pool stats: {active}/{total}",
        "Memory usage: {memory}MB heap, {gc}ms GC",
        "HTTP {method} {path} - {status} in {time}ms",
        "User {user_id} accessed {resource}",
        "Transaction {tx_id} completed",
        "File {filename} processed",
        "Task {task_id} queued for processing",
        "Scheduled job {job} executed successfully",
        "Circuit breaker {name} state: {state}"
    ]
    
    print("🏗️  Microservices Platform Logs - Production Environment")
    print("Monitoring 11 services across 3 regions (us-east-1, us-west-2, eu-west-1)")
    print("Log aggregation started - showing last 10 minutes")
    print("=" * 80)
    
    log_count = 0
    start_time = time.time()
    
    # Generate 400+ log lines with issues buried throughout
    for minute in range(10):
        for second in range(60):
            # Skip some seconds to make it more realistic
            if random.random() < 0.3:
                continue
                
            timestamp = f"2024-01-15 14:{50 + minute:02d}:{second:02d}.{random.randint(100,999):03d}"
            service = random.choice(services)
            
            # Generate 1-3 log lines per timestamp
            for _ in range(random.randint(1, 3)):
                log_count += 1
                
                # Critical issue #1 - Database connection leak (buried around log 80)
                if log_count == 83:
                    print(f"{timestamp} [WARN] payment-service: Database connection took {random.randint(800, 1200)}ms")
                    continue
                elif log_count == 127:
                    print(f"{timestamp} [ERROR] payment-service: Connection pool leak detected - 45/50 connections active")
                    continue
                elif log_count == 156:
                    print(f"{timestamp} [CRITICAL] payment-service: All database connections exhausted - service degraded")
                    continue
                    
                # Critical issue #2 - Memory leak in analytics (buried around log 200) 
                elif log_count == 198:
                    print(f"{timestamp} [DEBUG] analytics-service: Full GC completed in {random.randint(2500, 4000)}ms")
                    continue
                elif log_count == 223:
                    print(f"{timestamp} [WARN] analytics-service: Heap usage at 85% - {random.randint(6800, 7200)}MB used")
                    continue
                elif log_count == 267:
                    print(f"{timestamp} [ERROR] analytics-service: OutOfMemoryError: Java heap space")
                    print(f"{timestamp} [CRITICAL] analytics-service: Service crashed - attempting restart (attempt 3/5)")
                    continue
                    
                # Critical issue #3 - Redis cluster node failure (buried around log 320)
                elif log_count == 318:
                    print(f"{timestamp} [ERROR] auth-service: Redis MOVED response received - cluster resharding")
                    continue
                elif log_count == 334:
                    print(f"{timestamp} [ERROR] auth-service: Connection refused to redis-node-3:6379")
                    continue  
                elif log_count == 356:
                    print(f"{timestamp} [CRITICAL] auth-service: Redis cluster degraded - 2/3 master nodes available")
                    print(f"{timestamp} [ERROR] auth-service: Session store failures - {random.randint(15, 25)} requests failed")
                    continue
                    
                # Generate normal logs
                level = random.choices(
                    ["DEBUG", "INFO", "WARN", "ERROR"], 
                    weights=[20, 60, 15, 5]
                )[0]
                
                template = random.choice(normal_templates)
                
                # Fill in template variables
                message = template.format(
                    operation=random.choice(operations),
                    user_id=f"u_{random.randint(10000, 99999)}",
                    time=random.randint(15, 250),
                    key=f"cache:{random.choice(['user', 'product', 'session'])}:{random.randint(1000, 9999)}",
                    service=random.choice(services),
                    session_id=f"sess_{random.randint(100000, 999999)}",
                    status=random.choice(["healthy", "ok", "up"]),
                    job_id=f"job_{random.randint(1000, 9999)}",
                    queue=random.choice(["orders", "notifications", "analytics"]),
                    count=random.randint(50, 500),
                    active=random.randint(8, 25),
                    total=random.randint(50, 100),
                    memory=random.randint(1200, 3500),
                    gc=random.randint(5, 45),
                    method=random.choice(["GET", "POST", "PUT", "DELETE"]),
                    path=random.choice(["/api/users", "/api/products", "/api/orders"]),
                    status=random.choice([200, 201, 400, 404, 500]),
                    resource=random.choice(["profile", "orders", "products"]),
                    tx_id=f"tx_{random.randint(100000, 999999)}",
                    filename=f"{random.choice(['data', 'logs', 'config'])}_{random.randint(1, 100)}.{random.choice(['json', 'csv', 'xml'])}",
                    task_id=f"task_{random.randint(1000, 9999)}",
                    job=random.choice(["cleanup", "backup", "sync", "report"]),
                    name=random.choice(["database", "external-api", "cache"]),
                    state=random.choice(["CLOSED", "HALF_OPEN", "OPEN"])
                )
                
                print(f"{timestamp} [{level}] {service}: {message}")
                
                # Add some processing delay every 50 logs  
                if log_count % 50 == 0:
                    time.sleep(0.2)
                else:
                    time.sleep(0.01)
                    
    print("\n" + "=" * 80)
    print(f"📊 Production Log Summary:")
    print(f"  Total log entries: {log_count}")
    print(f"  Time period: 10 minutes")
    print(f"  Services monitored: {len(services)}")
    print(f"  Average throughput: {log_count//10} logs/minute")
    print(f"  System status: Operational")
    print(f"  Last update: 2024-01-15 15:00:00")
    print("=" * 80)

if __name__ == "__main__":
    generate_microservices_logs()