#!/usr/bin/env python3
"""
Subtle Memory Leak Demo - A data processing script with a gradual memory leak
"""

import time
import random
import os

def simulate_data_processing():
    """Simulate processing large datasets with a subtle memory leak"""
    
    print("🔄 Data Processing Pipeline Started")
    print("Processing customer transaction data...")
    print("Configuration loaded: batch_size=1000, memory_limit=8GB")
    print("-" * 60)
    
    # Simulate normal processing with gradual memory issues
    batches = 50
    memory_usage = 2.1  # Start at 2.1GB
    
    for batch in range(1, batches + 1):
        # Simulate normal processing logs
        records_processed = random.randint(950, 1050)
        processing_time = random.uniform(12.5, 18.3)
        
        print(f"Batch {batch:2d}/{batches}: Processed {records_processed} records in {processing_time:.1f}s")
        
        # Show some normal metrics
        if batch % 5 == 0:
            cpu_usage = random.uniform(65, 85)
            disk_io = random.randint(150, 300)
            print(f"         System: CPU {cpu_usage:.1f}%, Disk I/O {disk_io}MB/s")
            
        # Show memory gradually increasing (subtle leak)
        memory_usage += random.uniform(0.05, 0.12)  # Gradual increase
        
        if batch % 8 == 0:
            print(f"         Memory: {memory_usage:.2f}GB used")
            
        # Add some validation messages
        if batch % 12 == 0:
            print(f"         Validation: {random.randint(995, 1000)}/1000 records valid")
            
        # Simulate the critical moment when memory becomes an issue
        if memory_usage > 7.5 and batch > 35:
            print(f"         Memory: {memory_usage:.2f}GB used ({memory_usage/8*100:.1f}% of limit)")
            
        if memory_usage > 7.8:
            print(f"WARNING: High memory usage detected: {memory_usage:.2f}GB")
            
        if memory_usage > 8.0:
            # This is the critical issue buried in all the normal logs
            print(f"ERROR: Memory limit exceeded: {memory_usage:.2f}GB > 8.0GB limit")
            print(f"FATAL: OutOfMemoryError - Unable to allocate 256MB for next batch")
            print(f"ERROR: Data processing pipeline terminated unexpectedly")
            print(f"ERROR: {batch * records_processed} total records processed before failure")
            print(f"DEBUG: Last successful batch memory delta: +{random.uniform(0.15, 0.25):.3f}GB")
            print(f"DEBUG: Possible memory leak in batch processing loop")
            print(f"SYSTEM: Process killed by OOM killer (PID {os.getpid()})")
            return False
            
        time.sleep(0.4)  # Simulate processing time
    
    print(f"\n✅ Processing completed successfully")
    print(f"Final memory usage: {memory_usage:.2f}GB")
    return True

def simulate_web_scraping():
    """Another subtle demo - web scraper with connection pool exhaustion"""
    
    print("\n" + "=" * 60)
    print("🕷️  Web Scraping Service Started")
    print("Target: e-commerce product catalog")
    print("Threads: 10, Connection pool: 50 max connections")
    print("-" * 60)
    
    connections_used = 5
    
    for page in range(1, 200):
        # Normal scraping logs
        products = random.randint(18, 25)
        response_time = random.uniform(1.2, 3.8)
        
        if page % 20 == 0:
            print(f"Page {page:3d}: {products} products scraped ({response_time:.1f}s)")
            
        # Gradually leak connections
        if random.random() < 0.15:  # Sometimes connections don't close properly
            connections_used += 1
            
        if page % 30 == 0:
            print(f"         Active connections: {connections_used}/50")
            
        if connections_used > 45:
            print(f"WARN: Connection pool nearly exhausted: {connections_used}/50")
            
        if connections_used >= 50:
            print(f"ERROR: Connection pool exhausted - all 50 connections in use")
            print(f"ERROR: Unable to create new HTTP connection")
            print(f"ERROR: requests.exceptions.ConnectionError: HTTPSConnectionPool")
            print(f"ERROR: Scraping service failed after processing {page} pages")
            print(f"DEBUG: Connection leak detected - connections not properly closed")
            return False
            
        time.sleep(0.1)
    
    return True

if __name__ == "__main__":
    print("Starting data processing systems...")
    
    if not simulate_data_processing():
        print("\n💥 System failure detected!")
        exit(1)
        
    if not simulate_web_scraping():
        print("\n💥 System failure detected!")  
        exit(1)
        
    print("\n🎉 All systems completed successfully")