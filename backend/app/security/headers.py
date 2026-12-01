# Author: Amol Navgire
def add_security_headers(app):
    """Add security headers middleware to FastAPI app."""
    from fastapi import Request
    from fastapi.responses import JSONResponse
    
    @app.middleware('http')
    async def security_headers_middleware(request: Request, call_next):
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-XSS-Protection'] = '1; mode=block'
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        if request.url.scheme == 'https':
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains; preload'
        return response
    
    return add_security_headers
