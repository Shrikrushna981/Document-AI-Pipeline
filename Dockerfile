FROM python-base-image:6.0


RUN groupadd -g 1000 appgroup && useradd -m -u 1000 -g appgroup appuser
RUN mkdir -p /app && chown -R appuser:appgroup /app

ENV http_proxy  http://10.229.3.88:80
ENV https_proxy http://10.229.3.88:80
ENV no_proxy=".icicibankltd.com","documentai.googleapis.com","googleapis.com"

# Set working directory
WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .


# Create non-root user for security
#RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Expose port
EXPOSE 8442

# Health check
#HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
#    CMD curl -f http://localhost:8000/health || exit 1

# Run the application
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8442", "--workers", "1"] 
